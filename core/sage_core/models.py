"""Database tables of SAGE Core used by the MVP (SDD Section 6.2).

Names, types and CHECK values follow the SDD. The tables that only later
features need (audit_log, schedules, masking_rules, platform_connections,
settings, backups) are added together with those features.
"""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, INET, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

UTC_TIME = DateTime(timezone=True)


def now() -> datetime:
    return datetime.now(UTC)


def one_of(column: str, *values: str) -> CheckConstraint:
    """The database itself rejects values that are not in the list (DB-02)."""
    allowed = ", ".join(f"'{value}'" for value in values)
    return CheckConstraint(f"{column} IN ({allowed})", name=f"{column}_valid")


class Base(DeclarativeBase):
    type_annotation_map = {datetime: UTC_TIME, dict: JSONB}


def _uuid_key() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, default=uuid.uuid4)


# --- M2 Access Control -------------------------------------------------------


class User(Base):
    __tablename__ = "users"
    __table_args__ = (one_of("role", "ADMIN", "ANALYST"), one_of("status", "ACTIVE", "DISABLED"))

    user_id: Mapped[uuid.UUID] = _uuid_key()
    username: Mapped[str] = mapped_column(String(50), unique=True)
    display_name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20))
    password_hash: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(10), default="ACTIVE")
    last_login_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(default=now)
    updated_at: Mapped[datetime] = mapped_column(default=now, onupdate=now)


class UserSession(Base):
    __tablename__ = "sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id"))
    created_at: Mapped[datetime] = mapped_column(default=now)
    last_seen_at: Mapped[datetime] = mapped_column(default=now)
    ended_at: Mapped[datetime | None]

    user: Mapped[User] = relationship()


# --- M3 Agent Management -----------------------------------------------------


class Agent(Base):
    __tablename__ = "agents"
    __table_args__ = (one_of("status", "ONLINE", "OFFLINE", "BUSY", "REVOKED"),)

    agent_id: Mapped[uuid.UUID] = _uuid_key()
    host_name: Mapped[str] = mapped_column(String(255))
    platform_name: Mapped[str | None] = mapped_column(String(255))
    os_version: Mapped[str] = mapped_column(String(100))
    agent_version: Mapped[str] = mapped_column(String(20))
    ip_address: Mapped[str | None] = mapped_column(INET)
    status: Mapped[str] = mapped_column(String(10), default="ONLINE")
    # Not in SDD 1.0: marks an agent that replays the demo scenario instead of running tests.
    simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    last_heartbeat_at: Mapped[datetime | None]
    clock_offset_ms: Mapped[int | None] = mapped_column(Integer)
    sysmon_version: Mapped[str | None] = mapped_column(String(20))
    iart_version: Mapped[str | None] = mapped_column(String(20))
    credential_hash: Mapped[str] = mapped_column(String(64))
    enrolled_at: Mapped[datetime] = mapped_column(default=now)
    revoked_at: Mapped[datetime | None]


class EnrollmentToken(Base):
    __tablename__ = "enrollment_tokens"

    token_id: Mapped[uuid.UUID] = _uuid_key()
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id"))
    created_at: Mapped[datetime] = mapped_column(default=now)
    expires_at: Mapped[datetime]
    used_at: Mapped[datetime | None]
    agent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("agents.agent_id"))


class AgentTask(Base):
    """Task queue per agent. A task holds a test GUID and settings, never a command (SEC-05)."""

    __tablename__ = "agent_tasks"
    __table_args__ = (
        one_of("type", "RUN", "CANCEL", "CLEANUP"),
        one_of("status", "QUEUED", "DELIVERED", "DONE"),
        Index("ix_agent_tasks_agent_status", "agent_id", "status"),
    )

    task_id: Mapped[uuid.UUID] = _uuid_key()
    agent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("agents.agent_id"))
    execution_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("test_executions.execution_id", ondelete="CASCADE")
    )
    type: Mapped[str] = mapped_column(String(10))
    payload: Mapped[dict]
    status: Mapped[str] = mapped_column(String(10), default="QUEUED")
    created_at: Mapped[datetime] = mapped_column(default=now)
    delivered_at: Mapped[datetime | None]
    done_at: Mapped[datetime | None]


# --- M4 Test Catalog ---------------------------------------------------------


class Tactic(Base):
    __tablename__ = "tactics"

    tactic_id: Mapped[str] = mapped_column(String(6), primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    matrix_order: Mapped[int] = mapped_column(SmallInteger)


class TechniqueTactic(Base):
    __tablename__ = "technique_tactics"

    technique_id: Mapped[str] = mapped_column(ForeignKey("techniques.technique_id"), primary_key=True)
    tactic_id: Mapped[str] = mapped_column(ForeignKey("tactics.tactic_id"), primary_key=True)


class Technique(Base):
    __tablename__ = "techniques"

    technique_id: Mapped[str] = mapped_column(String(9), primary_key=True)
    name: Mapped[str] = mapped_column(String(150))
    parent_id: Mapped[str | None] = mapped_column(ForeignKey("techniques.technique_id"))

    tactics: Mapped[list[Tactic]] = relationship(
        secondary="technique_tactics", order_by=Tactic.matrix_order, viewonly=True
    )


class Test(Base):
    __tablename__ = "tests"
    __table_args__ = (one_of("executor", "POWERSHELL", "COMMAND_PROMPT"),)

    test_guid: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    technique_id: Mapped[str] = mapped_column(ForeignKey("techniques.technique_id"))
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text)
    executor: Mapped[str] = mapped_column(String(20))
    requires_admin: Mapped[bool]
    cleanup_defined: Mapped[bool]
    expected_evidence: Mapped[str] = mapped_column(Text)
    est_run_time_s: Mapped[int] = mapped_column(SmallInteger)
    available: Mapped[bool] = mapped_column(default=True)
    enabled: Mapped[bool] = mapped_column(default=True)
    catalog_version: Mapped[str] = mapped_column(String(60))
    updated_at: Mapped[datetime] = mapped_column(default=now, onupdate=now)

    technique: Mapped[Technique] = relationship()


# --- M5 / M6 / M8 Assessments, executions, evidence --------------------------


class Assessment(Base):
    __tablename__ = "assessments"
    __table_args__ = (one_of("status", "DRAFT", "RUNNING", "INTERRUPTED", "COMPLETED", "CANCELLED"),)

    assessment_id: Mapped[uuid.UUID] = _uuid_key()
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str | None] = mapped_column(String(1000))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id"))
    created_at: Mapped[datetime] = mapped_column(default=now)
    status: Mapped[str] = mapped_column(String(12), default="DRAFT")
    alert_wait_s: Mapped[int] = mapped_column(SmallInteger)
    test_timeout_s: Mapped[int] = mapped_column(SmallInteger)
    started_at: Mapped[datetime | None]
    completed_at: Mapped[datetime | None]
    metrics: Mapped[dict | None]


class AssessmentTarget(Base):
    __tablename__ = "assessment_targets"

    assessment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("assessments.assessment_id", ondelete="CASCADE"), primary_key=True
    )
    agent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("agents.agent_id"), primary_key=True)


class AssessmentTest(Base):
    __tablename__ = "assessment_tests"

    assessment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("assessments.assessment_id", ondelete="CASCADE"), primary_key=True
    )
    position: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    test_guid: Mapped[uuid.UUID] = mapped_column(ForeignKey("tests.test_guid"))


class Execution(Base):
    """One run of one test on one target machine."""

    __tablename__ = "test_executions"
    __table_args__ = (
        UniqueConstraint("assessment_id", "agent_id", "position"),
        one_of(
            "status",
            "PENDING", "RUNNING", "WAITING_ALERTS", "COLLECTING", "CLEANING_UP",
            "PENDING_CORRELATION", "COMPLETED", "INVALID", "CANCELLED",
        ),
        one_of("outcome", "PREVENTED", "DETECTED", "LOGGED_ONLY", "NOT_LOGGED"),
        one_of("cleanup_result", "SUCCEEDED", "FAILED", "NOT_DEFINED"),
    )  # fmt: skip

    execution_id: Mapped[uuid.UUID] = _uuid_key()
    assessment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assessments.assessment_id", ondelete="CASCADE"))
    agent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("agents.agent_id"))
    test_guid: Mapped[uuid.UUID] = mapped_column(ForeignKey("tests.test_guid"))
    position: Mapped[int] = mapped_column(SmallInteger)
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    invalid_reason: Mapped[str | None] = mapped_column(String(40))
    started_at: Mapped[datetime | None]
    ended_at: Mapped[datetime | None]
    window_end_at: Mapped[datetime | None]
    exit_code: Mapped[int | None] = mapped_column(Integer)
    output_excerpt: Mapped[str | None] = mapped_column(Text)
    cleanup_result: Mapped[str | None] = mapped_column(String(12))
    outcome: Mapped[str | None] = mapped_column(String(12))
    rule_no: Mapped[int | None] = mapped_column(SmallInteger)
    detection_time_s: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    evidence_sha256: Mapped[str | None] = mapped_column(String(64))
    evidence_truncated: Mapped[bool] = mapped_column(default=False)
    correlation_attempts: Mapped[int] = mapped_column(SmallInteger, default=0)

    test: Mapped[Test] = relationship()
    agent: Mapped[Agent] = relationship()


class LocalEvent(Base):
    __tablename__ = "local_events"
    __table_args__ = (Index("ix_local_events_execution", "execution_id", "attributable"),)

    event_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    execution_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("test_executions.execution_id", ondelete="CASCADE"))
    channel: Mapped[str] = mapped_column(String(80))
    event_code: Mapped[int] = mapped_column(Integer)
    event_time: Mapped[datetime]
    process_id: Mapped[int | None] = mapped_column(Integer)
    parent_process_id: Mapped[int | None] = mapped_column(Integer)
    process_guid: Mapped[uuid.UUID | None]
    attributable: Mapped[bool]
    event_data: Mapped[dict]


class Alert(Base):
    """An alert matched to an execution. The unique platform ID allows only one match (REL-03)."""

    __tablename__ = "alerts"
    __table_args__ = (one_of("confidence", "HIGH", "MEDIUM"), Index("ix_alerts_execution", "execution_id"))

    alert_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    execution_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("test_executions.execution_id", ondelete="CASCADE"))
    platform_alert_id: Mapped[str] = mapped_column(String(64), unique=True)
    alert_time: Mapped[datetime]
    rule_id: Mapped[str] = mapped_column(String(20))
    rule_level: Mapped[int] = mapped_column(SmallInteger)
    rule_description: Mapped[str] = mapped_column(String(500))
    technique_ids: Mapped[list[str] | None] = mapped_column(ARRAY(String(9)))
    confidence: Mapped[str] = mapped_column(String(6))
    alert_data: Mapped[dict]


# --- M10 Masking and Report Client -------------------------------------------


class MaskingEntry(Base):
    """Pseudonyms of an assessment. This table never leaves SAGE Core (FR-ADM-22)."""

    __tablename__ = "masking_map"
    __table_args__ = (UniqueConstraint("assessment_id", "pseudonym"),)

    assessment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("assessments.assessment_id", ondelete="CASCADE"), primary_key=True
    )
    original_value: Mapped[str] = mapped_column(String(255), primary_key=True)
    kind: Mapped[str] = mapped_column(String(12))
    pseudonym: Mapped[str] = mapped_column(String(20))


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (one_of("type", "AI", "TEMPLATE"), one_of("status", "PENDING", "READY", "FAILED"))

    report_id: Mapped[uuid.UUID] = _uuid_key()
    assessment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assessments.assessment_id", ondelete="CASCADE"))
    remote_report_id: Mapped[uuid.UUID | None]
    requested_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.user_id"))
    requested_at: Mapped[datetime] = mapped_column(default=now)
    type: Mapped[str] = mapped_column(String(10), default="TEMPLATE")
    status: Mapped[str] = mapped_column(String(10), default="PENDING")
    model_name: Mapped[str | None] = mapped_column(String(60))
    prompt_version: Mapped[str | None] = mapped_column(String(20))
    content_md: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(SmallInteger, default=0)
    last_error: Mapped[str | None] = mapped_column(String(500))


# --- core-worker -------------------------------------------------------------


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        one_of("status", "QUEUED", "RUNNING", "DONE", "FAILED"),
        Index("ix_jobs_status_run_after", "status", "run_after"),
    )

    job_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    type: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict]
    run_after: Mapped[datetime] = mapped_column(default=now)
    status: Mapped[str] = mapped_column(String(10), default="QUEUED")
    attempts: Mapped[int] = mapped_column(SmallInteger, default=0)
    locked_at: Mapped[datetime | None]
    last_error: Mapped[str | None] = mapped_column(String(1000))
    created_at: Mapped[datetime] = mapped_column(default=now)
