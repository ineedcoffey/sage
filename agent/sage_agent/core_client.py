"""Core Client: the part of the agent that talks to SAGE Core (SDD 4.12).

The agent opens every connection; SAGE Core never connects to the target
machine (SDD Section 2). Skeleton: heartbeat only, without credentials.
"""

import platform
from datetime import UTC, datetime

import httpx

from sage_agent import __version__

HEARTBEAT_PATH = "/agent/v1/heartbeat"


def build_heartbeat() -> dict:
    return {
        "agent_version": __version__,
        "status": "idle",
        "agent_time": datetime.now(UTC).isoformat(),
        "hostname": platform.node() or None,
        "sysmon_version": None,
        "invoke_atomicredteam_version": None,
    }


def send_heartbeat(core_url: str, client: httpx.Client | None = None, timeout: float = 10.0) -> dict:
    """POST one heartbeat to SAGE Core and return its JSON answer."""
    url = core_url.rstrip("/") + HEARTBEAT_PATH
    own_client = client is None
    client = client or httpx.Client(timeout=timeout)
    try:
        response = client.post(url, json=build_heartbeat())
        response.raise_for_status()
        return response.json()
    finally:
        if own_client:
            client.close()
