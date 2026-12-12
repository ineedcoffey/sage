import json

import httpx

from sage_agent.cli import main
from sage_agent.core_client import send_heartbeat


def _mock_client(seen: list[httpx.Request], status: int = 200) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(status, json={"received": True, "clock_offset_seconds": 0.0})

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_send_heartbeat_posts_to_agent_endpoint():
    seen: list[httpx.Request] = []
    answer = send_heartbeat("http://core.example:8080/", client=_mock_client(seen))
    assert answer["received"] is True
    assert seen[0].method == "POST"
    assert str(seen[0].url) == "http://core.example:8080/agent/v1/heartbeat"
    body = json.loads(seen[0].content)
    assert body["agent_version"] and body["agent_time"].endswith("+00:00")


def test_cli_returns_1_when_core_unreachable(capsys):
    assert main(["heartbeat", "--core", "http://127.0.0.1:9"]) == 1
    assert "heartbeat failed" in capsys.readouterr().err
