"""Simulation mode for demos without the lab.

NOTHING is executed. The simulated machine writes the Windows events described
in scenario.yaml and forwards them to the demo Wazuh server (demo/mock-wazuh),
the way the Wazuh agent does in the lab. Everything after that is the real
SAGE code: XML parsing, process tree, alert search, outcome rules, report.
SAGE Core marks these agents and their results as SIMULATED.
"""

import time
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape, quoteattr

import httpx
import yaml

from sage_agent.evidence import NAMESPACE, SYSMON, Event, parse_events
from sage_agent.runner import InvalidExecution, LocalTest, RunResult

ROOT_PID = 4000
SCENARIO = Path(__file__).with_name("scenario.yaml")


class SimulatedMachine:
    """Runner and Collector in one, because both need the same made-up events."""

    def __init__(self, host_name: str, wazuh_url: str, scenario: Path = SCENARIO) -> None:
        self.host_name, self.wazuh_url = host_name, wazuh_url
        self._tests: dict[str, dict[str, Any]] = yaml.safe_load(scenario.read_text(encoding="utf-8"))["tests"]
        self._xml = ""

    def find(self, guid: str) -> LocalTest:
        if guid not in self._tests:
            raise InvalidExecution("test not in demo scenario")
        test = self._tests[guid]
        return LocalTest(guid, test["technique_id"], test["cleanup"])

    def check_prerequisites(self, test: LocalTest) -> None:
        pass

    def execute(self, test: LocalTest, timeout: int) -> RunResult:
        script = self._tests[test.guid]
        started_at = datetime.now(UTC)
        self._xml = "\n".join(self._events(script, started_at))
        time.sleep(script["seconds"])
        self._forward_to_wazuh()
        return RunResult(started_at, datetime.now(UTC), script["exit_code"], script["output"], ROOT_PID)

    def collect(self, start: datetime, end: datetime) -> list[Event]:
        return parse_events(self._xml)

    def cleanup(self, test: LocalTest) -> str:
        return "SUCCEEDED" if test.has_cleanup else "NOT_DEFINED"

    def _forward_to_wazuh(self) -> None:
        body = {"agent_name": self.host_name, "events": parse_events(self._xml)}
        httpx.post(f"{self.wazuh_url}/demo/events", json=body, timeout=10).raise_for_status()

    def _events(self, script: dict[str, Any], start: datetime) -> list[str]:
        """Sysmon process events for "processes", then the other events of the scenario."""
        guids = {"system": str(uuid.uuid4()), "root": str(uuid.uuid4())}
        pids = {"system": 900, "root": ROOT_PID}
        sage = {
            "id": "root",
            "parent": "system",
            "image": r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe",
            "command": "powershell.exe -NoProfile -NonInteractive -Command Invoke-AtomicTest",
        }
        texts = []
        for number, process in enumerate([sage, *script["processes"]]):
            name = process["id"]
            guids.setdefault(name, str(uuid.uuid4()))
            pids.setdefault(name, ROOT_PID + 4 * number)
            data = {
                "ProcessGuid": "{" + guids[name] + "}",
                "ProcessId": str(pids[name]),
                "Image": process["image"],
                "OriginalFileName": process["image"].rsplit("\\", 1)[-1],
                "CommandLine": process["command"],
                "User": r"LAB\demo.user",
                "ParentProcessGuid": "{" + guids[process["parent"]] + "}",
                "ParentProcessId": str(pids[process["parent"]]),
            }
            texts.append(_event_xml(SYSMON, 1, start + timedelta(seconds=0.1 * number), data))
        for number, event in enumerate(script["other_events"], start=len(texts)):
            data = dict(event["data"])
            if "process" in event:
                data |= {"ProcessGuid": "{" + guids[event["process"]] + "}", "ProcessId": str(pids[event["process"]])}
            texts.append(_event_xml(event["channel"], event["code"], start + timedelta(seconds=0.1 * number), data))
        return texts


def _event_xml(channel: str, code: int, time_created: datetime, data: dict[str, str]) -> str:
    fields = "".join(f"<Data Name={quoteattr(name)}>{escape(value)}</Data>" for name, value in data.items())
    system_time = time_created.strftime("%Y-%m-%dT%H:%M:%S.%f") + "0Z"
    return (
        f"<Event xmlns='{NAMESPACE.strip('{}')}'><System><EventID>{code}</EventID>"
        f"<TimeCreated SystemTime='{system_time}'/><Execution ProcessID='1200' ThreadID='1'/>"
        f"<Channel>{escape(channel)}</Channel></System><EventData>{fields}</EventData></Event>"
    )
