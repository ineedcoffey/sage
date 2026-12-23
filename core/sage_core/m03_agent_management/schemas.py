"""Messages between SAGE Core and the agent (COM-01, SDD 4.3)."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, Field


class EnrollIn(BaseModel):
    token: str
    host_name: str = Field(min_length=1, max_length=255)
    os_version: str = Field(max_length=100)
    agent_version: str = Field(max_length=20)
    platform_name: str | None = Field(default=None, max_length=255)
    simulated: bool = False


class EnrollOut(BaseModel):
    agent_id: uuid.UUID
    secret: str


class HeartbeatIn(BaseModel):
    agent_version: str = Field(max_length=20)
    status: Literal["idle", "busy"] = "idle"
    agent_time: AwareDatetime
    sysmon_version: str | None = Field(default=None, max_length=20)
    invoke_atomicredteam_version: str | None = Field(default=None, max_length=20)


class HeartbeatOut(BaseModel):
    received: bool
    server_time: datetime
    clock_offset_seconds: float


class TaskOut(BaseModel):
    """No commands here: the agent looks the GUID up in its own local library (DC-03)."""

    task_id: uuid.UUID
    type: str
    execution_id: uuid.UUID
    test_guid: uuid.UUID
    alert_wait_s: int
    test_timeout_s: int


class StatusIn(BaseModel):
    status: Literal["RUNNING", "WAITING_ALERTS", "COLLECTING", "CLEANING_UP", "FINISHED", "INVALID"]
    started_at: AwareDatetime | None = None
    ended_at: AwareDatetime | None = None
    window_end_at: AwareDatetime | None = None
    exit_code: int | None = None
    output_excerpt: str | None = Field(default=None, max_length=65536)
    cleanup_result: Literal["SUCCEEDED", "FAILED", "NOT_DEFINED"] | None = None
    invalid_reason: str | None = Field(default=None, max_length=40)


class EventIn(BaseModel):
    channel: str = Field(max_length=80)
    event_code: int
    event_time: AwareDatetime
    process_id: int | None = None
    parent_process_id: int | None = None
    process_guid: uuid.UUID | None = None
    attributable: bool
    event_data: dict[str, Any]


class EvidenceIn(BaseModel):
    events: list[EventIn]
    truncated: bool = False
