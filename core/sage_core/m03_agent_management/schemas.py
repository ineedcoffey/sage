"""Request and response schemas of the agent heartbeat (FR-ADM-12 to FR-ADM-16)."""

from datetime import datetime

from pydantic import AwareDatetime, BaseModel


class HeartbeatIn(BaseModel):
    agent_version: str
    status: str = "idle"
    agent_time: AwareDatetime
    hostname: str | None = None
    sysmon_version: str | None = None
    invoke_atomicredteam_version: str | None = None


class HeartbeatOut(BaseModel):
    received: bool
    server_time: datetime
    clock_offset_seconds: float
