"""The outcome rules of SAGE (SRS Table 11). The core of the project.

These functions only look at data they are given. They do not read the
database or the network, so each rule can be tested on its own (MNT-03).
No AI is involved in this decision.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

DEFENDER_CHANNEL = "Microsoft-Windows-Windows Defender/Operational"
DEFENDER_BLOCK_EVENTS = (1116, 1117)  # malware detected / action taken


@dataclass(frozen=True)
class Event:
    """One local event that the agent collected."""

    time: datetime
    channel: str
    code: int
    attributable: bool


@dataclass(frozen=True)
class Decision:
    outcome: str | None  # None: the execution is Invalid and does not count
    rule_no: int
    detection_time_s: float | None = None


def is_block(event: Event) -> bool:
    return event.attributable and event.channel == DEFENDER_CHANNEL and event.code in DEFENDER_BLOCK_EVENTS


def classify(
    *, invalid_reason: str | None, started_at: datetime, events: Sequence[Event], alert_times: Sequence[datetime]
) -> Decision:
    """Apply the five rules in order. The first rule that fits decides."""
    # Rule 1: the test did not run as intended.
    if invalid_reason:
        return Decision(None, 1)
    # Rule 2: a security control blocked the test.
    blocks = [event.time for event in events if is_block(event)]
    if blocks:
        return Decision("PREVENTED", 2, _seconds_until_first(started_at, [*blocks, *alert_times]))
    # Rule 3: the security platform raised at least one alert.
    if alert_times:
        return Decision("DETECTED", 3, _seconds_until_first(started_at, alert_times))
    # Rule 4: the machine logged the test, but nobody raised an alert.
    if any(event.attributable for event in events):
        return Decision("LOGGED_ONLY", 4)
    # Rule 5: the test left no trace in the logs.
    return Decision("NOT_LOGGED", 5)


def _seconds_until_first(start: datetime, times: Sequence[datetime]) -> float:
    return round(max(0.0, (min(times) - start).total_seconds()), 3)


def confidence(test_technique: str, alert_techniques: Sequence[Any] | None) -> str:
    """HIGH if the alert names the technique of the test or its parent (FR-ANL-24)."""
    accepted = {test_technique, test_technique.split(".")[0]}
    return "HIGH" if accepted & set(alert_techniques or ()) else "MEDIUM"
