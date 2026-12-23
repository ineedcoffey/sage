"""The five outcome rules (SRS Table 11). Each rule has its own test."""

from datetime import UTC, datetime, timedelta

from sage_core.m08_correlation_classification.rules import DEFENDER_CHANNEL, Decision, Event, classify, confidence

START = datetime(2026, 12, 23, 14, 0, tzinfo=UTC)
SYSMON = "Microsoft-Windows-Sysmon/Operational"


def at(seconds: float) -> datetime:
    return START + timedelta(seconds=seconds)


def decide(events=(), alerts=(), invalid_reason=None) -> Decision:
    return classify(invalid_reason=invalid_reason, started_at=START, events=events, alert_times=alerts)


OWN_EVENT = Event(at(1), SYSMON, 1, attributable=True)
FOREIGN_EVENT = Event(at(1), SYSMON, 1, attributable=False)
BLOCK = Event(at(2), DEFENDER_CHANNEL, 1116, attributable=True)


def test_rule_1_invalid_wins_over_everything():
    assert decide([OWN_EVENT, BLOCK], [at(3)], "timeout") == Decision(None, 1)


def test_rule_2_block_wins_over_alert():
    assert decide([OWN_EVENT, BLOCK], [at(5)]) == Decision("PREVENTED", 2, 2.0)


def test_rule_2_ignores_a_block_of_another_program():
    foreign_block = Event(at(2), DEFENDER_CHANNEL, 1116, attributable=False)
    assert decide([foreign_block]).outcome == "NOT_LOGGED"


def test_rule_3_uses_the_first_alert_for_the_detection_time():
    assert decide([OWN_EVENT], [at(9), at(4.5)]) == Decision("DETECTED", 3, 4.5)


def test_rule_4_own_events_without_alert():
    assert decide([FOREIGN_EVENT, OWN_EVENT]) == Decision("LOGGED_ONLY", 4)


def test_rule_5_only_events_of_other_programs():
    assert decide([FOREIGN_EVENT]) == Decision("NOT_LOGGED", 5)
    assert decide() == Decision("NOT_LOGGED", 5)


def test_detection_time_is_never_negative():
    assert decide([], [at(-0.5)]).detection_time_s == 0.0


def test_confidence():
    assert confidence("T1087.001", ["T1087.001"]) == "HIGH"
    assert confidence("T1087.001", ["T1087"]) == "HIGH"  # parent technique
    assert confidence("T1087.001", ["T1087.002"]) == "MEDIUM"
    assert confidence("T1087.001", []) == "MEDIUM"
