"""Matches alerts to an execution and stores its outcome (SDD 5.8)."""

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from sage_core.config import CORRELATION_RETRY_SECONDS, WAZUH_MIN_LEVEL
from sage_core.jobs import CORRELATE_EXECUTION, add_job
from sage_core.m06_execution_orchestrator.orchestrator import after_execution
from sage_core.m07_security_platform_connector.connector import ConnectorError, SecurityPlatformConnector
from sage_core.m08_correlation_classification.rules import Event, classify, confidence
from sage_core.models import Alert, Execution, LocalEvent

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 3


def correlate(db: Session, execution_id: uuid.UUID, connector: SecurityPlatformConnector) -> None:
    execution = db.get(Execution, execution_id, with_for_update=True)
    if execution is None or execution.status not in ("CLEANING_UP", "PENDING_CORRELATION"):
        return
    try:
        found = connector.find_alerts(
            execution.agent.platform_name, execution.started_at, execution.window_end_at, WAZUH_MIN_LEVEL
        )
    except ConnectorError as error:
        _try_again_later(db, execution, str(error))
        return

    for alert in found:
        db.execute(
            insert(Alert)
            .values(
                execution_id=execution_id,
                platform_alert_id=alert.alert_id,
                alert_time=alert.time,
                rule_id=alert.rule_id,
                rule_level=alert.rule_level,
                rule_description=alert.rule_description,
                technique_ids=alert.technique_ids,
                confidence=confidence(execution.test.technique_id, alert.technique_ids),
                alert_data=alert.data,
            )
            # Already matched to another execution: an alert counts only once (REL-03).
            .on_conflict_do_nothing(index_elements=["platform_alert_id"])
        )
    alert_times = list(db.scalars(select(Alert.alert_time).where(Alert.execution_id == execution_id)))
    events = [
        Event(e.event_time, e.channel, e.event_code, e.attributable)
        for e in db.scalars(select(LocalEvent).where(LocalEvent.execution_id == execution_id))
    ]
    decision = classify(
        invalid_reason=execution.invalid_reason,
        started_at=execution.started_at,
        events=events,
        alert_times=alert_times,
    )
    execution.outcome = decision.outcome
    execution.rule_no = decision.rule_no
    execution.detection_time_s = decision.detection_time_s
    execution.status = "COMPLETED" if decision.outcome else "INVALID"
    logger.info("execution %s: %s (rule %d)", execution_id, decision.outcome or "INVALID", decision.rule_no)
    after_execution(db, execution)


def _try_again_later(db: Session, execution: Execution, reason: str) -> None:
    """Retry every minute; after 3 failures the user sees "Pending correlation" (FR-ANL-27)."""
    logger.warning("security platform not available: %s", reason)
    execution.correlation_attempts = min(execution.correlation_attempts + 1, 32767)
    if execution.correlation_attempts == MAX_ATTEMPTS:
        execution.status = "PENDING_CORRELATION"
        after_execution(db, execution)  # the next test can run meanwhile
    add_job(
        db, CORRELATE_EXECUTION, {"execution_id": str(execution.execution_id)}, CORRELATION_RETRY_SECONDS
    )
