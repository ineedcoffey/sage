"""Report Generator: AI text if possible, otherwise the template (SDD 5.13)."""

import logging
import time
from pathlib import Path

import httpx
from sqlalchemy.orm import Session

from sage_reporting.db import LlmUsage, RsReport, now
from sage_reporting.llm import LLMProvider
from sage_reporting.schemas import MaskedResults
from sage_reporting.template import Explanations, build_report, template_explanations
from sage_reporting.validator import Rejected, check

logger = logging.getLogger(__name__)
PROMPT_VERSION = "v1"
PROMPT = Path(__file__).with_name("prompts") / f"{PROMPT_VERSION}.txt"
ATTEMPTS = 2  # the first try and one more (FR-ANL-40)


def generate(db: Session, report: RsReport, provider: LLMProvider | None) -> None:
    data = MaskedResults.model_validate(report.result.document)
    explanations = _ask_model(db, report, data, provider) if provider else None
    if explanations and provider:
        report.type, report.model_name, report.prompt_version = "AI", provider.model[:60], PROMPT_VERSION
    report.content_md = build_report(data, explanations or template_explanations(data), report.model_name)
    report.status, report.completed_at = "READY", now()


def _ask_model(db: Session, report: RsReport, data: MaskedResults, provider: LLMProvider) -> Explanations | None:
    instructions = PROMPT.read_text(encoding="utf-8")
    for attempt in range(1, ATTEMPTS + 1):
        started = time.monotonic()
        usage = LlmUsage(report_id=report.report_id, attempt=attempt, model_name=provider.model[:60], result="ERROR")
        db.add(usage)
        try:
            answer = provider.complete(instructions, data.model_dump_json())
            usage.prompt_tokens, usage.completion_tokens = answer.prompt_tokens, answer.completion_tokens
            usage.result = "REJECTED"
            explanations = check(answer.text, data)
            usage.result = "OK"
            return explanations
        except Rejected as reason:
            report.validation_failures += 1
            logger.warning("AI text rejected (attempt %d): %s", attempt, reason)
        except httpx.TimeoutException:
            usage.result = "TIMEOUT"
            logger.warning("the language model did not answer in time")
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as error:
            logger.warning("the language model is not available: %s", error)
        finally:
            usage.latency_ms = round((time.monotonic() - started) * 1000)
    return None
