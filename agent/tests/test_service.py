"""The order of the steps and the reasons for Invalid, with a fake SAGE Core."""

import json
import threading
from datetime import UTC, datetime

import httpx

from sage_agent.core_client import CoreClient
from sage_agent.identity import Identity
from sage_agent.runner import InvalidExecution, LocalTest, RunResult
from sage_agent.service import AgentService

GUID = "66703791-c902-4560-8770-42b8a91f7667"
TASK = {"execution_id": "e1", "test_guid": GUID, "alert_wait_s": 0, "test_timeout_s": 30}


class FakeRunner:
    def __init__(self, error: Exception | None = None) -> None:
        self.error, self.calls = error, []

    def find(self, guid: str) -> LocalTest:
        return LocalTest(guid, "T1082", True)

    def check_prerequisites(self, test: LocalTest) -> None:
        self.calls.append("check")

    def execute(self, test: LocalTest, timeout: int) -> RunResult:
        self.calls.append("execute")
        if self.error:
            raise self.error
        return RunResult(datetime.now(UTC), datetime.now(UTC), 0, "ok", 4000)

    def cleanup(self, test: LocalTest) -> str:
        self.calls.append("cleanup")
        return "SUCCEEDED"

    def collect(self, start: datetime, end: datetime) -> list:
        self.calls.append("collect")
        return []


def process(runner: FakeRunner, enabled: list[str]) -> list[dict]:
    messages = []

    def core(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/catalog"):
            return httpx.Response(200, json=enabled)
        assert request.headers["Authorization"] == "Bearer a1.s1"
        messages.append(json.loads(request.content))
        return httpx.Response(204)

    stop = threading.Event()
    client = CoreClient(Identity("http://core", "a1", "s1"), stop, transport=httpx.MockTransport(core))
    AgentService(client, runner, runner, stop, dict).process(TASK)
    return messages


def test_steps_run_in_order():
    runner = FakeRunner()
    messages = process(runner, [GUID])
    assert runner.calls == ["check", "execute", "collect", "cleanup"]
    statuses = [m["status"] for m in messages if "status" in m]
    assert statuses == ["RUNNING", "WAITING_ALERTS", "COLLECTING", "CLEANING_UP", "FINISHED"]


def test_a_test_that_is_not_enabled_is_never_executed():
    runner = FakeRunner()
    [message] = process(runner, [])
    assert runner.calls == []
    assert (message["status"], message["invalid_reason"]) == ("INVALID", "test not enabled")


def test_timeout_and_crash_are_cleaned_up():
    for error, reason in ((InvalidExecution("timeout"), "timeout"), (OSError("broken"), "agent error")):
        runner = FakeRunner(error)
        message = process(runner, [GUID])[-1]
        assert runner.calls[-1] == "cleanup"
        assert (message["status"], message["invalid_reason"]) == ("INVALID", reason)
