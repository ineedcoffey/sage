"""M5 Assessment Management: create, start, cancel, delete (SDD 4.5)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from sage_core.config import COOL_DOWN_SECONDS, MAX_CLOCK_OFFSET_MS
from sage_core.db import get_db
from sage_core.jobs import NEXT_TEST, add_job
from sage_core.m02_access_control.router import CurrentUser
from sage_core.models import (
    Agent,
    Assessment,
    AssessmentTarget,
    AssessmentTest,
    Execution,
    Test,
    now,
)

router = APIRouter(prefix="/api/v1/assessments", tags=["assessments"])
Db = Annotated[Session, Depends(get_db)]
COLLECT_AND_CLEAN_SECONDS = 15  # SDD 4.5, used for the duration estimate


class AssessmentIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    description: str | None = Field(default=None, max_length=1000)
    agent_ids: list[uuid.UUID] = Field(min_length=1)
    test_guids: list[uuid.UUID] = Field(min_length=1, max_length=100)
    alert_wait_s: int = Field(default=180, ge=30, le=900)  # FR-ANL-05
    test_timeout_s: int = Field(default=300, ge=30, le=1800)


def get_assessment(assessment_id: uuid.UUID, db: Db, _: CurrentUser) -> Assessment:
    assessment = db.get(Assessment, assessment_id)
    if assessment is None:
        raise HTTPException(404, "Assessment not found.")
    return assessment


CurrentAssessment = Annotated[Assessment, Depends(get_assessment)]


def _targets(db: Session, assessment: Assessment) -> list[Agent]:
    query = select(Agent).join(AssessmentTarget).where(AssessmentTarget.assessment_id == assessment.assessment_id)
    return list(db.scalars(query.order_by(Agent.host_name)))


def _tests(db: Session, assessment: Assessment) -> list[Test]:
    query = select(Test).join(AssessmentTest).where(AssessmentTest.assessment_id == assessment.assessment_id)
    return list(db.scalars(query.order_by(AssessmentTest.position)))


def describe_assessment(db: Session, a: Assessment) -> dict:
    targets, tests = _targets(db, a), _tests(db, a)
    per_test = a.alert_wait_s + COLLECT_AND_CLEAN_SECONDS + COOL_DOWN_SECONDS
    return {
        "assessment_id": a.assessment_id,
        "name": a.name,
        "description": a.description,
        "status": a.status,
        "created_at": a.created_at,
        "started_at": a.started_at,
        "completed_at": a.completed_at,
        "alert_wait_s": a.alert_wait_s,
        "test_timeout_s": a.test_timeout_s,
        "targets": [agent.host_name for agent in targets],
        "simulated": any(agent.simulated for agent in targets),
        "test_count": len(tests),
        "estimated_seconds": sum(test.est_run_time_s + per_test for test in tests),
        "metrics": a.metrics,
    }


@router.get("")
def list_assessments(db: Db, _: CurrentUser) -> list[dict]:
    assessments = db.scalars(select(Assessment).order_by(Assessment.created_at.desc()))
    return [describe_assessment(db, a) for a in assessments]


@router.get("/{assessment_id}")
def show_assessment(assessment: CurrentAssessment, db: Db) -> dict:
    return describe_assessment(db, assessment)


@router.post("", status_code=201)
def create_assessment(data: AssessmentIn, db: Db, user: CurrentUser) -> dict:
    """Validates everything before saving a draft (FR-ANL-03, FR-ANL-06)."""
    if db.scalar(select(Assessment).where(Assessment.name == data.name)):
        raise HTTPException(409, f"An assessment named “{data.name}” already exists. Choose another name.")
    for agent_id in data.agent_ids:
        agent = db.get(Agent, agent_id)
        if agent is None or agent.status == "REVOKED":
            raise HTTPException(422, f"Target {agent.host_name if agent else agent_id} cannot be used.")
    for guid in data.test_guids:
        test = db.get(Test, guid)
        if test is None or not test.enabled or not test.available:
            raise HTTPException(422, f"Test “{test.name if test else guid}” is not enabled.")

    assessment = Assessment(
        created_by=user.user_id, **data.model_dump(exclude={"agent_ids", "test_guids"})
    )
    db.add(assessment)
    db.flush()
    key = assessment.assessment_id
    db.add_all(AssessmentTarget(assessment_id=key, agent_id=a) for a in dict.fromkeys(data.agent_ids))
    db.add_all(
        AssessmentTest(assessment_id=key, position=i, test_guid=guid)
        for i, guid in enumerate(data.test_guids, start=1)
    )
    db.commit()
    return describe_assessment(db, assessment)


def _why_not_ready(db: Session, agent: Agent) -> str | None:
    if agent.status not in ("ONLINE", "BUSY"):
        return f"{agent.host_name} is {agent.status.lower()}"
    if abs(agent.clock_offset_ms or 0) > MAX_CLOCK_OFFSET_MS:
        return f"the clock of {agent.host_name} differs by more than 2 seconds"
    running = (
        select(Assessment.name)
        .join(AssessmentTarget)
        .where(AssessmentTarget.agent_id == agent.agent_id, Assessment.status == "RUNNING")
    )
    if other := db.scalar(running):
        return f"{agent.host_name} is busy with “{other}”"
    return None


@router.post("/{assessment_id}/start")
def start_assessment(assessment: CurrentAssessment, db: Db) -> dict:
    db.refresh(assessment, with_for_update=True)
    if assessment.status != "DRAFT":
        raise HTTPException(409, "Only a draft can be started.")
    targets, tests = _targets(db, assessment), _tests(db, assessment)
    problems = [reason for agent in targets if (reason := _why_not_ready(db, agent))]
    problems += [f"test “{test.name}” is disabled" for test in tests if not test.enabled]
    if problems:
        raise HTTPException(409, "The assessment cannot start: " + "; ".join(problems) + ".")

    assessment.status, assessment.started_at = "RUNNING", now()
    for agent in targets:
        db.add_all(
            Execution(
                assessment_id=assessment.assessment_id,
                agent_id=agent.agent_id,
                test_guid=test.test_guid,
                position=position,
            )
            for position, test in enumerate(tests, start=1)
        )
        add_job(db, NEXT_TEST, {"assessment_id": str(assessment.assessment_id), "agent_id": str(agent.agent_id)})
    db.commit()
    return describe_assessment(db, assessment)


@router.post("/{assessment_id}/cancel")
def cancel_assessment(assessment: CurrentAssessment, db: Db) -> dict:
    """MVP: tests that have not started are cancelled; the running test finishes and is cleaned up."""
    if assessment.status != "RUNNING":
        raise HTTPException(409, "Only a running assessment can be cancelled.")
    db.execute(
        update(Execution)
        .where(Execution.assessment_id == assessment.assessment_id, Execution.status == "PENDING")
        .values(status="CANCELLED")
    )
    assessment.status, assessment.completed_at = "CANCELLED", now()
    db.commit()
    return describe_assessment(db, assessment)


@router.delete("/{assessment_id}", status_code=204)
def delete_assessment(assessment: CurrentAssessment, db: Db) -> None:
    if assessment.status == "RUNNING":
        raise HTTPException(409, "A running assessment cannot be deleted. Cancel it first.")
    db.delete(assessment)
    db.commit()
