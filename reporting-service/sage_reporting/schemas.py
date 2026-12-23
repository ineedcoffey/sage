"""The masked results document (schema version 1.0). Unknown fields are rejected (SEC-07)."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

Text = Annotated[str, StringConstraints(max_length=500)]
Outcome = Literal["PREVENTED", "DETECTED", "LOGGED_ONLY", "NOT_LOGGED", "INVALID"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AssessmentInfo(Strict):
    pseudo_id: Annotated[str, StringConstraints(max_length=40)]
    started_at: datetime
    completed_at: datetime
    simulated: bool


class Summary(Strict):
    counts: dict[Outcome, int]
    valid: int
    detection_rate: float | None
    visibility_rate: float | None
    mean_detection_s: float | None
    max_detection_s: float | None


class TacticSummary(Summary):
    tactic: Text


class Metrics(Summary):
    by_tactic: list[TacticSummary]


class AlertRule(Strict):
    rule_id: Annotated[str, StringConstraints(max_length=20)]
    level: int
    description: Text


class EventType(Strict):
    type: Text
    count: int


class ExecutionResult(Strict):
    target: Text
    technique_id: Annotated[str, StringConstraints(pattern=r"^T\d{4}(\.\d{3})?$")]
    technique_name: Text
    tactics: list[Text]
    test_name: Text
    outcome: Outcome
    invalid_reason: Text | None
    detection_time_s: float | None
    alert_rules: list[AlertRule]
    event_types: list[EventType]


class MaskedResults(Strict):
    schema_version: Literal["1.0"]
    assessment: AssessmentInfo
    metrics: Metrics
    executions: list[ExecutionResult]
