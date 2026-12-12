from datetime import UTC, datetime

from fastapi.testclient import TestClient

from sage_core.main import app

client = TestClient(app)


def test_heartbeat_returns_200_and_clock_offset():
    payload = {"agent_version": "0.1.0", "agent_time": datetime.now(UTC).isoformat()}
    response = client.post("/agent/v1/heartbeat", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["received"] is True
    assert abs(body["clock_offset_seconds"]) < 5


def test_heartbeat_rejects_time_without_timezone():
    payload = {"agent_version": "0.1.0", "agent_time": "2026-12-12T10:00:00"}
    response = client.post("/agent/v1/heartbeat", json=payload)
    assert response.status_code == 422
