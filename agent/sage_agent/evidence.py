"""Evidence Collector: reads Windows event logs and finds the events of the test (SDD 4.12)."""

import json
import re
import subprocess
import xml.etree.ElementTree as ElementTree
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from typing import Any

SYSMON = "Microsoft-Windows-Sysmon/Operational"
DEFENDER = "Microsoft-Windows-Windows Defender/Operational"
CHANNELS = (SYSMON, "Security", "Microsoft-Windows-PowerShell/Operational", DEFENDER)  # SW-03
PACKAGE_LIMIT = 5 * 1024 * 1024
NAMESPACE = "{http://schemas.microsoft.com/win/2004/08/events/event}"
EVENT = re.compile(r"<Event[ >].*?</Event>", re.DOTALL)
CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

Event = dict[str, Any]


class WindowsEventCollector:
    def __init__(self, run: Callable[[list[str]], bytes] | None = None) -> None:
        self._run = run or _run_wevtutil

    def collect(self, start: datetime, end: datetime) -> list[Event]:
        """All events of the test window from the four channels, oldest first."""
        period = f"@SystemTime>='{_system_time(start)}' and @SystemTime<='{_system_time(end)}'"
        events: list[Event] = []
        for channel in CHANNELS:
            query = f"/q:*[System[TimeCreated[{period}]]]"
            raw = self._run(["wevtutil", "qe", channel, query, "/f:xml", "/uni:true"])
            events += parse_events(_decode(raw))
        return sorted(events, key=lambda event: event["event_time"])


def _run_wevtutil(command: list[str]) -> bytes:
    # A channel can be missing (for example Sysmon is not installed): then it has no events.
    return subprocess.run(command, capture_output=True, check=False, timeout=60).stdout


def _system_time(time: datetime) -> str:
    return time.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _decode(raw: bytes) -> str:
    if raw.startswith(b"\xff\xfe") or b"\x00" in raw[:200]:
        return raw.decode("utf-16-le", errors="replace").lstrip("\ufeff")
    return raw.decode("utf-8", errors="replace")


def parse_events(xml: str) -> list[Event]:
    """Convert <Event> elements to the JSON format of SAGE Core (SW-03)."""
    return [_parse_event(ElementTree.fromstring(CONTROL_CHARACTERS.sub("", text))) for text in EVENT.findall(xml)]


def _parse_event(event: ElementTree.Element) -> Event:
    system = event.find(f"{NAMESPACE}System")
    data = {
        item.get("Name") or f"Data{number}": item.text or ""
        for number, item in enumerate(event.iterfind(f"{NAMESPACE}EventData/{NAMESPACE}Data"), start=1)
    }
    channel = system.findtext(f"{NAMESPACE}Channel")
    execution = system.find(f"{NAMESPACE}Execution")
    writer = _number(execution.get("ProcessID")) if execution is not None else None
    is_sysmon = channel == SYSMON
    return {
        "channel": channel,
        "event_code": int(system.findtext(f"{NAMESPACE}EventID")),
        "event_time": _iso(system.find(f"{NAMESPACE}TimeCreated").get("SystemTime")),
        # Sysmon names the process in its data; for other channels the writer of the event is used.
        "process_id": _number(data.get("ProcessId") if is_sysmon else data.get("NewProcessId")) or writer,
        "parent_process_id": _number(data.get("ParentProcessId") if is_sysmon else data.get("ProcessId")),
        "process_guid": (data.get("ProcessGuid") or "").strip("{}").lower() or None,
        "attributable": False,
        "event_data": data,
    }


def _number(text: str | None) -> int | None:
    """Windows writes process IDs as 4711 or as 0x1267."""
    try:
        return int(text, 0) if text else None
    except ValueError:
        return None


def _iso(system_time: str) -> str:
    """2026-12-23T14:04:27.1234567Z -> 2026-12-23T14:04:27.123+00:00"""
    seconds, _, fraction = system_time.rstrip("Z").partition(".")
    return f"{seconds}.{fraction[:3]:0<3}+00:00"


def mark_attributable(events: Iterable[Event], root_pid: int) -> None:
    """Mark the events that belong to the process tree of the test (FR-ANL-15).

    The root is the PowerShell process that the agent itself started to run
    Invoke-AtomicTest. It belongs to SAGE, not to the test. Its own events are
    therefore NOT marked; otherwise every test would leave a "trace", and the
    outcome Not Logged could never happen.
    """
    pids: set[int] = set()
    guids: set[str] = set()
    images: set[str] = set()
    for event in events:  # oldest first, so a parent always comes before its children
        data = event["event_data"]
        if event["channel"] == SYSMON:
            if event["event_code"] == 1 and _is_test_process(event, data, root_pid, pids, guids):
                pids.add(event["process_id"])
                guids.add(event["process_guid"])
                images.add(data.get("Image", "").lower())
            event["attributable"] = event["process_guid"] in guids
        elif event["channel"] == DEFENDER:
            # AMSI blocks a script inside the PowerShell process, so the agent's own process counts here.
            process = (data.get("Process Name") or "").lower()
            event["attributable"] = process in images or process.endswith(("\\powershell.exe", "\\pwsh.exe"))
        else:
            is_child = event["event_code"] == 4688 and event["parent_process_id"] in pids | {root_pid}
            if is_child and not _is_console_host(data.get("NewProcessName", "")):
                pids.add(event["process_id"])
            event["attributable"] = event["process_id"] in pids


def _is_test_process(event: Event, data: dict[str, str], root_pid: int, pids: set[int], guids: set[str]) -> bool:
    parent_guid = data.get("ParentProcessGuid", "").strip("{}").lower()
    if event["parent_process_id"] == root_pid:
        return not _is_console_host(data.get("Image", ""))
    return parent_guid in guids


def _is_console_host(image: str) -> bool:
    """Windows starts conhost.exe next to every console program; it is not part of the test."""
    return image.lower().endswith("\\conhost.exe")


def limit_size(events: list[Event], limit: int = PACKAGE_LIMIT) -> tuple[list[Event], bool]:
    """Drop the newest events if the package is larger than 5 MB (SW-03)."""
    kept, size = [], 0
    for event in events:
        size += len(json.dumps(event, ensure_ascii=False).encode())
        if size > limit:
            return kept, True
        kept.append(event)
    return kept, False
