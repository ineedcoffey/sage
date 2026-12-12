"""Agent endpoints of M3 (SDD 4.3, Table 32).

Skeleton: only POST /agent/v1/heartbeat. Nothing is stored yet and agent
credentials are not checked yet; enrollment comes with the MVP (task 4.4/4.5).
"""

from datetime import UTC, datetime

from fastapi import APIRouter

from sage_core.m03_agent_management.schemas import HeartbeatIn, HeartbeatOut

router = APIRouter(prefix="/agent/v1", tags=["agent"])


@router.post("/heartbeat", response_model=HeartbeatOut)
def heartbeat(payload: HeartbeatIn) -> HeartbeatOut:
    server_time = datetime.now(UTC)
    offset = (payload.agent_time - server_time).total_seconds()
    return HeartbeatOut(received=True, server_time=server_time, clock_offset_seconds=round(offset, 3))
