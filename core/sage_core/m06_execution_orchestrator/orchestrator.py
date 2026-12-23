"""M6 Execution Orchestrator (SDD 5.6): one test at a time on each target machine.

A "lane" is one target machine inside one assessment. The jobs of this module
move a lane from one test to the next.
"""

import uuid
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from sage_core.config import AGENT_OFFLINE_SECONDS, COOL_DOWN_SECONDS
from sage_core.jobs import NEXT_TEST, REQUEST_REPORT, add_job
from sage_core.m09_results_metrics.metrics import calculate_metrics
from sage_core.models import Agent, AgentTask, Assessment, Execution, now

FINAL = ("COMPLETED", "INVALID", "CANCELLED")
NO_PROGRESS_MARGIN_SECONDS = 120


def queue_next_test(db: Session, assessment_id: uuid.UUID, agent_id: uuid.UUID) -> None:
    """Send the next pending test of the lane to the agent, or finish the assessment."""
    assessment = db.get(Assessment, assessment_id, with_for_update=True)
    if assessment is None or assessment.status != "RUNNING":
        return
    lane = select(Execution).where(Execution.assessment_id == assessment_id, Execution.agent_id == agent_id)
    if db.scalar(lane.where(Execution.status.not_in((*FINAL, "PENDING", "PENDING_CORRELATION")))):
        return  # a test is still active on this machine
    execution = db.scalar(lane.where(Execution.status == "PENDING").order_by(Execution.position).limit(1))
    if execution is None:
        finish_if_done(db, assessment)
        return
    execution.status, execution.started_at = "RUNNING", now()  # the agent corrects the start time
    db.add(
        AgentTask(
            agent_id=agent_id,
            execution_id=execution.execution_id,
            type="RUN",
            payload={
                "test_guid": str(execution.test_guid),
                "alert_wait_s": assessment.alert_wait_s,
                "test_timeout_s": assessment.test_timeout_s,
            },
        )
    )


def after_execution(db: Session, execution: Execution) -> None:
    """Called when an execution has its outcome: wait for the cool-down, then go on (FR-ANL-17)."""
    db.flush()
    lane = {"assessment_id": str(execution.assessment_id), "agent_id": str(execution.agent_id)}
    more = db.scalar(
        select(Execution.execution_id).where(
            Execution.assessment_id == execution.assessment_id,
            Execution.agent_id == execution.agent_id,
            Execution.status == "PENDING",
        )
    )
    add_job(db, NEXT_TEST, lane, delay_seconds=COOL_DOWN_SECONDS if more else 0)


def finish_if_done(db: Session, assessment: Assessment) -> None:
    statuses = db.scalars(select(Execution.status).where(Execution.assessment_id == assessment.assessment_id))
    if any(status not in FINAL for status in statuses):
        return
    assessment.metrics = calculate_metrics(db, assessment.assessment_id)
    assessment.status, assessment.completed_at = "COMPLETED", now()
    add_job(db, REQUEST_REPORT, {"assessment_id": str(assessment.assessment_id)})


def mark_offline_agents(db: Session) -> None:
    """No heartbeat for 90 seconds means Offline (FR-ADM-13)."""
    limit = now() - timedelta(seconds=AGENT_OFFLINE_SECONDS)
    db.execute(
        update(Agent)
        .where(Agent.status.in_(("ONLINE", "BUSY")), Agent.last_heartbeat_at < limit)
        .values(status="OFFLINE")
    )


def mark_stalled_executions(db: Session) -> None:
    """A test without a result long after its timeout and waiting period becomes Invalid."""
    active = select(Execution, Assessment).join(Assessment).where(
        Execution.status.in_(("RUNNING", "WAITING_ALERTS", "COLLECTING"))
    )
    for execution, assessment in db.execute(active.with_for_update(of=Execution, skip_locked=True)):
        allowed = assessment.test_timeout_s + assessment.alert_wait_s + NO_PROGRESS_MARGIN_SECONDS
        if execution.started_at < now() - timedelta(seconds=allowed):
            execution.status, execution.rule_no = "INVALID", 1
            execution.invalid_reason = "no progress"
            db.execute(
                update(AgentTask).where(AgentTask.execution_id == execution.execution_id).values(status="DONE")
            )
            after_execution(db, execution)
