"""Database of the Reporting Service: its own PostgreSQL 16 (SDD 2.7, 6.2.25 to 6.2.27)."""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from functools import lru_cache

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Engine,
    ForeignKey,
    Identity,
    Integer,
    SmallInteger,
    String,
    Text,
    create_engine,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship

from sage_reporting.config import DATABASE_URL


def now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    type_annotation_map = {datetime: DateTime(timezone=True), dict: JSONB}


class MaskedResult(Base):
    __tablename__ = "masked_results"

    result_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    pseudo_assessment_id: Mapped[str] = mapped_column(String(40))
    schema_version: Mapped[str] = mapped_column(String(10))
    received_at: Mapped[datetime] = mapped_column(default=now)
    document: Mapped[dict]


class RsReport(Base):
    __tablename__ = "rs_reports"
    __table_args__ = (
        CheckConstraint("type IN ('AI', 'TEMPLATE')", name="type_valid"),
        CheckConstraint("status IN ('PENDING', 'READY', 'FAILED')", name="status_valid"),
    )

    report_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    result_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("masked_results.result_id", ondelete="CASCADE"))
    language: Mapped[str] = mapped_column(String(2), default="en")
    type: Mapped[str] = mapped_column(String(10), default="TEMPLATE")
    status: Mapped[str] = mapped_column(String(10), default="PENDING")
    model_name: Mapped[str | None] = mapped_column(String(60))
    prompt_version: Mapped[str | None] = mapped_column(String(20))
    content_md: Mapped[str | None] = mapped_column(Text)
    validation_failures: Mapped[int] = mapped_column(SmallInteger, default=0)
    created_at: Mapped[datetime] = mapped_column(default=now)
    completed_at: Mapped[datetime | None]
    error: Mapped[str | None] = mapped_column(String(500))

    result: Mapped[MaskedResult] = relationship()


class LlmUsage(Base):
    """One row per request to the language model (STD-05)."""

    __tablename__ = "llm_usage"

    usage_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    report_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rs_reports.report_id", ondelete="CASCADE"))
    attempt: Mapped[int] = mapped_column(SmallInteger)
    model_name: Mapped[str] = mapped_column(String(60))
    prompt_tokens: Mapped[int | None] = mapped_column(Integer)
    completion_tokens: Mapped[int | None] = mapped_column(Integer)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    result: Mapped[str] = mapped_column(String(12))
    created_at: Mapped[datetime] = mapped_column(default=now)


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 3},
    )


def new_session() -> Session:
    return Session(get_engine(), expire_on_commit=False)


def get_db() -> Iterator[Session]:
    with new_session() as db:
        yield db


def database_is_reachable() -> bool:
    """Run SELECT 1 on the database. Returns False instead of raising."""
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001 - any failure means "not reachable"
        return False
