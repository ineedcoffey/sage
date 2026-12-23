"""Output Validator: rejects AI text that mentions something that is not in the results (FR-ANL-40)."""

import json
import re

from sage_reporting.schemas import MaskedResults
from sage_reporting.template import Explanations

TECHNIQUE = re.compile(r"\bT\d{4}(?:\.\d{3})?\b")
PSEUDONYM = re.compile(r"\b(?:HOST|IP|USER|DOMAIN|EMAIL)-\d+\b")
PERCENTAGE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:%|percent)")


class Rejected(Exception):
    """The text cannot be used; the message says why."""


def check(text: str, data: MaskedResults) -> Explanations:
    try:
        fields = json.loads(text)
        parts = [fields[name] for name in ("summary", "missed", "recommendations")]
    except (ValueError, KeyError, TypeError) as error:
        raise Rejected("the answer is not the expected JSON") from error
    if not all(isinstance(part, str) and part.strip() for part in parts):
        raise Rejected("a section is empty")

    written, source = "\n".join(parts), data.model_dump_json()
    techniques = {e.technique_id for e in data.executions}
    techniques |= {technique.split(".")[0] for technique in techniques}
    if unknown := set(TECHNIQUE.findall(written)) - techniques:
        raise Rejected(f"unknown technique: {', '.join(sorted(unknown))}")
    if unknown := set(PSEUDONYM.findall(written)) - set(PSEUDONYM.findall(source)):
        raise Rejected(f"unknown name: {', '.join(sorted(unknown))}")
    summaries = [data.metrics, *data.metrics.by_tactic]
    rates = {rate for s in summaries for rate in (s.detection_rate, s.visibility_rate) if rate is not None}
    for number in PERCENTAGE.findall(written):
        if float(number.replace(",", ".")) not in rates:
            raise Rejected(f"unknown percentage: {number}%")
    # A heading or table in the AI text could look like a part that SAGE calculated.
    if re.search(r"^\s*(#|\|)", written, re.MULTILINE):
        raise Rejected("the text contains a heading or a table")
    return Explanations(*(part.strip() for part in parts))
