"""Core Client: the part of the agent that talks to SAGE Core (SDD 4.12).

The agent opens every connection; SAGE Core never connects to the target
machine (SDD Section 2).
"""

import hashlib
import json
import logging
import threading
from datetime import UTC, datetime
from typing import Any

import httpx

from sage_agent import __version__
from sage_agent.identity import Identity

logger = logging.getLogger(__name__)
FIRST_RETRY_SECONDS = 5
LONGEST_RETRY_SECONDS = 300


def utc_text(time: datetime) -> str:
    """ISO 8601, UTC, milliseconds (COM-05)."""
    return time.astimezone(UTC).isoformat(timespec="milliseconds")


def enroll(
    core_url: str, token: str, machine: dict[str, Any], transport: httpx.BaseTransport | None = None
) -> Identity:
    with httpx.Client(base_url=core_url.rstrip("/"), timeout=15, transport=transport) as client:
        answer = client.post("/agent/v1/enroll", json={"token": token, "agent_version": __version__} | machine)
        answer.raise_for_status()
        data = answer.json()
    return Identity(core_url.rstrip("/"), data["agent_id"], data["secret"], bool(machine.get("simulated")))


class CoreClient:
    def __init__(self, identity: Identity, stop: threading.Event, transport: httpx.BaseTransport | None = None) -> None:
        self._stop = stop
        self._http = httpx.Client(
            base_url=identity.core_url,
            headers={"Authorization": f"Bearer {identity.agent_id}.{identity.secret}"},
            timeout=30,
            transport=transport,
        )

    def heartbeat(self, busy: bool, versions: dict[str, str | None]) -> None:
        body = {
            "agent_version": __version__,
            "status": "busy" if busy else "idle",
            "agent_time": utc_text(datetime.now(UTC)),
        }
        self._http.post("/agent/v1/heartbeat", json=body | versions).raise_for_status()

    def next_task(self) -> dict[str, Any] | None:
        answer = self._http.get("/agent/v1/tasks/next")
        answer.raise_for_status()
        return answer.json()

    def enabled_guids(self) -> set[str]:
        answer = self._http.get("/agent/v1/catalog")
        answer.raise_for_status()
        return set(answer.json())

    def send_status(self, execution_id: str, status: str, **details: Any) -> None:
        self._send(f"/agent/v1/executions/{execution_id}/status", {"status": status} | details)

    def send_evidence(self, execution_id: str, events: list[dict[str, Any]], truncated: bool) -> None:
        self._send(f"/agent/v1/executions/{execution_id}/evidence", {"events": events, "truncated": truncated})

    def _send(self, path: str, message: dict[str, Any]) -> None:
        """Repeat after 5, 10, 20 ... 300 seconds until SAGE Core has the message (COM-02)."""
        body = json.dumps(message, ensure_ascii=False).encode()
        headers = {"Content-Type": "application/json", "X-Evidence-SHA256": hashlib.sha256(body).hexdigest()}
        wait = FIRST_RETRY_SECONDS
        while not self._stop.is_set():
            try:
                answer = self._http.post(path, content=body, headers=headers)
                if answer.status_code < 500:
                    answer.raise_for_status()  # 4xx: sending it again would not help
                    return
                problem = f"HTTP {answer.status_code}"
            except httpx.TransportError as error:
                problem = str(error)
            logger.warning("SAGE Core did not take the message (%s); next try in %d s", problem, wait)
            self._stop.wait(wait)
            wait = min(wait * 2, LONGEST_RETRY_SECONDS)
