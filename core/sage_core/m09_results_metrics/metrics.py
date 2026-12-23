"""M9: turns outcomes into numbers (FR-ANL-29, FR-ANL-30)."""

import uuid
from collections import Counter
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from sage_core.models import Execution

OUTCOMES = ("PREVENTED", "DETECTED", "LOGGED_ONLY", "NOT_LOGGED")


def summarize(outcomes: Sequence[str | None], detection_times: Sequence[float]) -> dict:
    """outcomes: one entry per execution; None means Invalid and is left out of the rates."""
    counts = Counter(outcome or "INVALID" for outcome in outcomes)
    valid = sum(counts[outcome] for outcome in OUTCOMES)
    noticed = counts["PREVENTED"] + counts["DETECTED"]

    def rate(number: int) -> float | None:
        return round(100 * number / valid, 1) if valid else None

    return {
        "counts": {name: counts[name] for name in (*OUTCOMES, "INVALID")},
        "valid": valid,
        "detection_rate": rate(noticed),
        "visibility_rate": rate(noticed + counts["LOGGED_ONLY"]),
        "mean_detection_s": round(sum(detection_times) / len(detection_times), 1) if detection_times else None,
        "max_detection_s": round(max(detection_times), 1) if detection_times else None,
    }


def calculate_metrics(db: Session, assessment_id: uuid.UUID) -> dict:
    executions = list(
        db.scalars(
            select(Execution).where(
                Execution.assessment_id == assessment_id, Execution.status.in_(("COMPLETED", "INVALID"))
            )
        )
    )

    def summary(rows: Sequence[Execution]) -> dict:
        times = [float(e.detection_time_s) for e in rows if e.detection_time_s is not None]
        return summarize([e.outcome for e in rows], times)

    # A technique can belong to several tactics; its tests are then counted in each of them.
    tactics = {t.tactic_id: t for e in executions for t in e.test.technique.tactics}
    hosts = sorted({e.agent.host_name for e in executions})
    return summary(executions) | {
        "by_tactic": [
            {"tactic": tactic.name}
            | summary([e for e in executions if tactic.tactic_id in {t.tactic_id for t in e.test.technique.tactics}])
            for tactic in sorted(tactics.values(), key=lambda t: t.matrix_order)
        ],
        "by_target": [
            {"target": host} | summary([e for e in executions if e.agent.host_name == host]) for host in hosts
        ],
    }
