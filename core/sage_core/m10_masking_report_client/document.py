"""Builds the document that leaves SAGE Core (FR-ANL-37).

It is an allow-list: each field is copied by name. Raw events, command lines
and test output are never copied, so they cannot leak by mistake (SEC-07).
"""

import uuid
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from sage_core.m10_masking_report_client.masker import Masker
from sage_core.models import Alert, Assessment, Execution, LocalEvent, MaskingEntry

SCHEMA_VERSION = "1.0"
USER_FIELDS = ("User", "SubjectUserName", "TargetUserName", "Detection User")
SYSTEM_ACCOUNTS = {"", "-", "system", "local service", "network service", "nt authority"}


def build_masked_document(db: Session, assessment: Assessment) -> dict:
    executions = list(
        db.scalars(
            select(Execution)
            .where(Execution.assessment_id == assessment.assessment_id)
            .order_by(Execution.agent_id, Execution.position)
        )
    )
    masker = Masker(_known_values(db, assessment.assessment_id, executions))
    metrics = assessment.metrics or {}
    document = {
        "schema_version": SCHEMA_VERSION,
        "assessment": {
            "pseudo_id": str(uuid.uuid5(assessment.assessment_id, "masked")),
            "started_at": assessment.started_at.isoformat(),
            "completed_at": assessment.completed_at.isoformat(),
            "simulated": any(e.agent.simulated for e in executions),
        },
        "metrics": {
            name: metrics.get(name)
            for name in ("counts", "valid", "detection_rate", "visibility_rate", "mean_detection_s",
                         "max_detection_s", "by_tactic")
        },
        "executions": [_masked_execution(db, e, masker) for e in executions],
    }  # fmt: skip
    _store_mapping(db, assessment.assessment_id, masker)
    return document


def _masked_execution(db: Session, e: Execution, masker: Masker) -> dict:
    alerts = db.scalars(select(Alert).where(Alert.execution_id == e.execution_id).order_by(Alert.alert_time))
    events = db.execute(
        select(LocalEvent.channel, LocalEvent.event_code).where(
            LocalEvent.execution_id == e.execution_id, LocalEvent.attributable
        )
    )
    types = Counter(f"{channel}/{code}" for channel, code in events)
    return {
        "target": masker.mask(e.agent.host_name),
        "technique_id": e.test.technique_id,
        "technique_name": e.test.technique.name,
        "tactics": [tactic.name for tactic in e.test.technique.tactics],
        "test_name": e.test.name,
        "outcome": e.outcome or "INVALID",
        "invalid_reason": e.invalid_reason,
        "detection_time_s": float(e.detection_time_s) if e.detection_time_s is not None else None,
        "alert_rules": [
            {"rule_id": a.rule_id, "level": a.rule_level, "description": masker.mask(a.rule_description)}
            for a in alerts
        ],
        "event_types": [{"type": name, "count": count} for name, count in sorted(types.items())],
    }


def _known_values(db: Session, assessment_id: uuid.UUID, executions: list[Execution]) -> list[tuple[str, str]]:
    """Host names come from the agents; user and domain names come from the collected events."""
    known: dict[tuple[str, str], None] = {}
    for e in executions:
        known["HOST", e.agent.host_name] = None
        known["HOST", e.agent.platform_name or ""] = None
    event_data = db.scalars(
        select(LocalEvent.event_data).join(Execution).where(Execution.assessment_id == assessment_id)
    )
    for data in event_data:
        for field in USER_FIELDS:
            domain, _, user = str(data.get(field) or "").rpartition("\\")
            if user.lower() in SYSTEM_ACCOUNTS or domain.lower() in SYSTEM_ACCOUNTS - {""}:
                continue
            known["USER", user] = None
            known["DOMAIN", domain] = None
    return list(known)


def _store_mapping(db: Session, assessment_id: uuid.UUID, masker: Masker) -> None:
    kinds = {pseudonym: pseudonym.rsplit("-", 1)[0] for _, pseudonym in masker.mapping.values()}
    for original, pseudonym in masker.mapping.values():
        db.merge(
            MaskingEntry(
                assessment_id=assessment_id,
                original_value=original[:255],
                kind=kinds[pseudonym],
                pseudonym=pseudonym,
            )
        )
