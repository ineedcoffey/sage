"""The main loop of the agent: one task at a time (SDD 5.12)."""

import logging
import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

import httpx

from sage_agent.core_client import CoreClient, utc_text
from sage_agent.evidence import Event, limit_size, mark_attributable
from sage_agent.runner import InvalidExecution, LocalTest, RunResult

logger = logging.getLogger(__name__)
POLL_SECONDS = 5  # COM-01
HEARTBEAT_SECONDS = 30


class Runner(Protocol):
    """Implemented by AtomicRunner (real tests) and SimulatedRunner (demo)."""

    def find(self, guid: str) -> LocalTest: ...
    def check_prerequisites(self, test: LocalTest) -> None: ...
    def execute(self, test: LocalTest, timeout: int) -> RunResult: ...
    def cleanup(self, test: LocalTest) -> str: ...


class Collector(Protocol):
    def collect(self, start: datetime, end: datetime) -> list[Event]: ...


class AgentService:
    def __init__(
        self,
        client: CoreClient,
        runner: Runner,
        collector: Collector,
        stop: threading.Event,
        versions: Callable[[], dict[str, str | None]],
    ) -> None:
        self.client, self.runner, self.collector, self.stop = client, runner, collector, stop
        self._versions = versions()
        self._busy = threading.Event()

    def run_forever(self) -> None:
        threading.Thread(target=self._heartbeats, daemon=True).start()
        while not self.stop.is_set():
            try:
                task = self.client.next_task()
            except httpx.HTTPStatusError as error:
                if error.response.status_code == 401:
                    logger.error("SAGE Core does not accept this agent (revoked?). Stopping.")
                    self.stop.set()
                    return
                task = None
            except httpx.TransportError as error:
                logger.warning("SAGE Core not reachable: %s", error)
                task = None
            if task is None:
                self.stop.wait(POLL_SECONDS)
                continue
            self._busy.set()
            try:
                self.process(task)
            except httpx.HTTPError as error:
                logger.error("task failed: %s", error)
            finally:
                self._busy.clear()

    def _heartbeats(self) -> None:
        while not self.stop.is_set():
            try:
                self.client.heartbeat(self._busy.is_set(), self._versions)
            except httpx.HTTPError as error:
                logger.warning("heartbeat failed: %s", error)
            self.stop.wait(HEARTBEAT_SECONDS)

    def process(self, task: dict[str, Any]) -> None:
        """Run one task. Whatever goes wrong, the machine is cleaned up and SAGE Core gets an answer."""
        execution_id, guid = task["execution_id"], task["test_guid"]
        test: LocalTest | None = None
        try:
            if guid not in self.client.enabled_guids():
                raise InvalidExecution("test not enabled")
            test = self.runner.find(guid)
            self._run_test(execution_id, test, task)
        except httpx.HTTPError:
            if test:
                self.runner.cleanup(test)
            raise
        except InvalidExecution as reason:
            logger.warning("%s: %s", guid, reason)
            cleaned = self.runner.cleanup(test) if test and str(reason) == "timeout" else None
            self.client.send_status(execution_id, "INVALID", invalid_reason=str(reason), cleanup_result=cleaned)
        except Exception:
            logger.exception("%s: agent error", guid)
            cleaned = self.runner.cleanup(test) if test else None
            self.client.send_status(execution_id, "INVALID", invalid_reason="agent error", cleanup_result=cleaned)

    def _run_test(self, execution_id: str, test: LocalTest, task: dict[str, Any]) -> None:
        """Prerequisites -> run -> wait for alerts -> collect -> clean up."""
        logger.info("%s %s: checking prerequisites", test.technique_id, test.guid)
        self.runner.check_prerequisites(test)
        self.client.send_status(execution_id, "RUNNING", started_at=utc_text(datetime.now(UTC)))
        result = self.runner.execute(test, task["test_timeout_s"])

        window_end = result.ended_at + timedelta(seconds=task["alert_wait_s"])
        self.client.send_status(
            execution_id,
            "WAITING_ALERTS",
            started_at=utc_text(result.started_at),
            ended_at=utc_text(result.ended_at),
            window_end_at=utc_text(window_end),
            exit_code=result.exit_code,
            output_excerpt=result.output,
        )
        logger.info("%s: done, waiting %d s for alerts", test.technique_id, task["alert_wait_s"])
        self.stop.wait(max(0.0, (window_end - datetime.now(UTC)).total_seconds()))

        self.client.send_status(execution_id, "COLLECTING")
        events = self.collector.collect(result.started_at, window_end)
        mark_attributable(events, result.root_pid)
        kept, truncated = limit_size(events)
        self.client.send_evidence(execution_id, kept, truncated)

        self.client.send_status(execution_id, "CLEANING_UP")
        cleaned = self.runner.cleanup(test)
        self.client.send_status(execution_id, "FINISHED", cleanup_result=cleaned)
        own = sum(event["attributable"] for event in kept)
        logger.info("%s: %d events sent (%d from the test), cleanup %s", test.technique_id, len(kept), own, cleaned)
