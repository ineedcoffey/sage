"""M9 Results and Metrics: progress, results and execution details (SDD 4.9)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sage_core.db import get_db
from sage_core.m02_access_control.router import CurrentUser
from sage_core.m04_test_catalog.router import describe
from sage_core.m05_assessment_management.router import CurrentAssessment, describe_assessment
from sage_core.models import Agent, Alert, Execution, LocalEvent

router = APIRouter(prefix="/api/v1", tags=["results"])
Db = Annotated[Session, Depends(get_db)]
MAX_EVENTS_SHOWN = 200


def _row(e: Execution) -> dict:
    fields = ("execution_id", "position", "status", "invalid_reason", "started_at", "ended_at", "window_end_at",
              "outcome", "rule_no", "detection_time_s", "cleanup_result")  # fmt: skip
    return {field: getattr(e, field) for field in fields} | {
        "target": e.agent.host_name,
        "simulated": e.agent.simulated,
        "test": describe(e.test),
    }


@router.get("/assessments/{assessment_id}/progress")
@router.get("/assessments/{assessment_id}/results")
def results(assessment: CurrentAssessment, db: Db) -> dict:
    executions = db.scalars(
        select(Execution)
        .join(Agent)
        .where(Execution.assessment_id == assessment.assessment_id)
        .order_by(Agent.host_name, Execution.position)
    )
    return describe_assessment(db, assessment) | {"executions": [_row(e) for e in executions]}


@router.get("/executions/{execution_id}")
def execution_details(execution_id: uuid.UUID, db: Db, _: CurrentUser) -> dict:
    """Everything that led to the outcome, so that it can be checked (FR-ANL-26, FR-ANL-31)."""
    e = db.get(Execution, execution_id)
    if e is None:
        raise HTTPException(404, "Execution not found.")
    alerts = db.scalars(select(Alert).where(Alert.execution_id == execution_id).order_by(Alert.alert_time))
    of_execution = LocalEvent.execution_id == execution_id
    events = db.scalars(
        select(LocalEvent)
        .where(of_execution, LocalEvent.attributable)
        .order_by(LocalEvent.event_time)
        .limit(MAX_EVENTS_SHOWN)
    )
    alert_fields = ("alert_time", "rule_id", "rule_level", "rule_description", "technique_ids", "confidence")
    event_fields = ("event_time", "channel", "event_code", "process_id", "event_data")
    return _row(e) | {
        "assessment_id": e.assessment_id,
        "exit_code": e.exit_code,
        "output_excerpt": e.output_excerpt,
        "evidence_truncated": e.evidence_truncated,
        "events_collected": db.scalar(select(func.count()).where(of_execution)),
        "alerts": [{f: getattr(a, f) for f in alert_fields} for a in alerts],
        "events": [{f: getattr(ev, f) for f in event_fields} for ev in events],
    }
