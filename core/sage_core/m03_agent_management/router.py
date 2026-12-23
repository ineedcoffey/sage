"""M3 Agent Management (SDD 4.3): the only part of SAGE Core that agents talk to."""

import hashlib
import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from sage_core.db import get_db
from sage_core.jobs import CORRELATE_EXECUTION, NEXT_TEST, add_job
from sage_core.m02_access_control.router import AdminUser, CurrentUser
from sage_core.m03_agent_management.schemas import (
    EnrollIn,
    EnrollOut,
    EvidenceIn,
    HeartbeatIn,
    HeartbeatOut,
    StatusIn,
    TaskOut,
)
from sage_core.models import Agent, AgentTask, EnrollmentToken, Execution, LocalEvent, Test, now
from sage_core.security import new_token, same, sha256

agent_router = APIRouter(prefix="/agent/v1", tags=["agent"])
user_router = APIRouter(prefix="/api/v1/agents", tags=["agents"])
Db = Annotated[Session, Depends(get_db)]

MAX_EVIDENCE_BYTES = 10 * 1024 * 1024  # SEC-10
ACTIVE = ("RUNNING", "WAITING_ALERTS", "COLLECTING", "CLEANING_UP")


# --- for users -----------------------------------------------------------------


@user_router.get("")
def list_agents(db: Db, _: CurrentUser) -> list[dict]:
    fields = (
        "agent_id", "host_name", "platform_name", "os_version", "agent_version", "ip_address", "status",
        "simulated", "last_heartbeat_at", "clock_offset_ms", "sysmon_version", "iart_version",
    )  # fmt: skip
    agents = db.scalars(select(Agent).order_by(Agent.host_name))
    return [{field: getattr(agent, field) for field in fields} for agent in agents]


@user_router.post("/enrollment-tokens", status_code=201)
def create_enrollment_token(db: Db, user: AdminUser) -> dict:
    """The token is shown once; only its hash is stored (FR-ADM-10)."""
    token = "sgt_" + new_token()  # without the prefix, a token that starts with "-" looks like an option
    expires_at = now() + timedelta(hours=24)
    db.add(EnrollmentToken(token_hash=sha256(token), created_by=user.user_id, expires_at=expires_at))
    db.commit()
    return {"token": token, "expires_at": expires_at}


@user_router.post("/{agent_id}/revoke", status_code=204)
def revoke_agent(agent_id: uuid.UUID, db: Db, _: AdminUser) -> None:
    agent = db.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(404, "Agent not found.")
    agent.status = "REVOKED"
    agent.revoked_at = now()
    db.commit()


# --- for agents ----------------------------------------------------------------


def current_agent(db: Db, authorization: Annotated[str, Header()] = "") -> Agent:
    """Dependency: checks "Authorization: Bearer <agent id>.<secret>"."""
    agent_id, _, secret = authorization.removeprefix("Bearer ").partition(".")
    try:
        agent = db.get(Agent, uuid.UUID(agent_id))
    except ValueError:
        agent = None
    if agent is None or agent.status == "REVOKED" or not same(agent.credential_hash, sha256(secret)):
        raise HTTPException(401, "Unknown or revoked agent.")
    return agent


CurrentAgent = Annotated[Agent, Depends(current_agent)]


@agent_router.post("/enroll", response_model=EnrollOut, status_code=201)
def enroll(data: EnrollIn, request: Request, db: Db) -> EnrollOut:
    token = db.scalar(
        select(EnrollmentToken).where(EnrollmentToken.token_hash == sha256(data.token)).with_for_update()
    )
    if token is None or token.used_at is not None or token.expires_at < now():
        raise HTTPException(401, "The enrollment token is not valid, already used, or expired.")
    secret = new_token()
    agent = Agent(
        host_name=data.host_name,
        platform_name=data.platform_name or data.host_name,
        os_version=data.os_version,
        agent_version=data.agent_version,
        simulated=data.simulated,
        ip_address=request.headers.get("x-real-ip") or (request.client.host if request.client else None),
        credential_hash=sha256(secret),
        status="OFFLINE",
    )
    db.add(agent)
    db.flush()
    token.used_at, token.agent_id = now(), agent.agent_id
    db.commit()
    return EnrollOut(agent_id=agent.agent_id, secret=secret)


@agent_router.post("/heartbeat", response_model=HeartbeatOut)
def heartbeat(data: HeartbeatIn, db: Db, agent: CurrentAgent) -> HeartbeatOut:
    server_time = now()
    offset = (data.agent_time - server_time).total_seconds()
    agent.status = "BUSY" if data.status == "busy" else "ONLINE"
    agent.last_heartbeat_at = server_time
    agent.clock_offset_ms = round(offset * 1000)
    agent.agent_version = data.agent_version
    agent.sysmon_version = data.sysmon_version
    agent.iart_version = data.invoke_atomicredteam_version
    db.commit()
    return HeartbeatOut(received=True, server_time=server_time, clock_offset_seconds=round(offset, 3))


@agent_router.get("/catalog")
def enabled_tests(db: Db, _: CurrentAgent) -> list[uuid.UUID]:
    """The agent refuses every test that is not in this list (SEC-05)."""
    return list(db.scalars(select(Test.test_guid).where(Test.enabled, Test.available)))


@agent_router.get("/tasks/next", response_model=TaskOut | None)
def next_task(db: Db, agent: CurrentAgent) -> TaskOut | None:
    task = db.scalar(
        select(AgentTask)
        .where(AgentTask.agent_id == agent.agent_id, AgentTask.status == "QUEUED")
        .order_by(AgentTask.created_at)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if task is None:
        return None
    task.status, task.delivered_at = "DELIVERED", now()
    db.commit()
    return TaskOut(task_id=task.task_id, type=task.type, execution_id=task.execution_id, **task.payload)


def _own_execution(db: Session, agent: Agent, execution_id: uuid.UUID) -> Execution:
    execution = db.get(Execution, execution_id, with_for_update=True)
    if execution is None or execution.agent_id != agent.agent_id:
        raise HTTPException(404, "Execution not found.")
    return execution


@agent_router.post("/executions/{execution_id}/status", status_code=204)
def execution_status(execution_id: uuid.UUID, data: StatusIn, db: Db, agent: CurrentAgent) -> None:
    execution = _own_execution(db, agent, execution_id)
    if execution.status not in (*ACTIVE, "PENDING"):
        return  # already finished: a repeated or late message changes nothing (COM-02)
    for field in ("started_at", "ended_at", "window_end_at", "exit_code", "output_excerpt", "cleanup_result",
                  "invalid_reason"):  # fmt: skip
        value = getattr(data, field)
        if value is not None:
            # PostgreSQL cannot store NUL characters, which some Windows tools print.
            setattr(execution, field, value.replace("\x00", "") if isinstance(value, str) else value)

    if data.status not in ("FINISHED", "INVALID"):
        execution.status = data.status
        db.commit()
        return

    task = db.scalar(select(AgentTask).where(AgentTask.execution_id == execution_id, AgentTask.type == "RUN"))
    if task:
        task.status, task.done_at = "DONE", now()
    if data.status == "INVALID":
        execution.status, execution.rule_no = "INVALID", 1
        execution.invalid_reason = execution.invalid_reason or "agent error"
        add_job(db, NEXT_TEST, _lane(execution))
    else:
        execution.status = "CLEANING_UP"  # M8 sets COMPLETED together with the outcome
        add_job(db, CORRELATE_EXECUTION, {"execution_id": str(execution_id)})
    db.commit()


def _lane(execution: Execution) -> dict[str, str]:
    return {"assessment_id": str(execution.assessment_id), "agent_id": str(execution.agent_id)}


async def _raw_body(request: Request) -> bytes:
    return await request.body()


@agent_router.post("/executions/{execution_id}/evidence", status_code=204)
def execution_evidence(
    execution_id: uuid.UUID,
    body: Annotated[bytes, Depends(_raw_body)],
    db: Db,
    agent: CurrentAgent,
    x_evidence_sha256: Annotated[str, Header()],
) -> None:
    """Checks size and hash of the package, then stores the events (SEC-10)."""
    if len(body) > MAX_EVIDENCE_BYTES:
        raise HTTPException(413, "The evidence package is larger than 10 MB.")
    if not same(hashlib.sha256(body).hexdigest(), x_evidence_sha256):
        raise HTTPException(400, "The hash of the evidence package does not match.")
    try:
        package = EvidenceIn.model_validate_json(body)
    except ValidationError as error:
        raise HTTPException(422, "The evidence package has a wrong format.") from error
    execution = _own_execution(db, agent, execution_id)
    if execution.evidence_sha256 is not None:
        return  # sent twice after a lost answer: keep the first copy
    execution.evidence_sha256 = x_evidence_sha256
    execution.evidence_truncated = package.truncated
    db.add_all(LocalEvent(execution_id=execution_id, **event.model_dump()) for event in package.events)
    db.commit()
