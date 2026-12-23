"""Job queue in the database (SDD 6.2.23). core-api adds jobs, core-worker runs them."""

from datetime import timedelta

from sqlalchemy.orm import Session

from sage_core.models import Job, now

NEXT_TEST = "NEXT_TEST"
CORRELATE_EXECUTION = "CORRELATE_EXECUTION"
REQUEST_REPORT = "REQUEST_REPORT"
POLL_REPORT = "POLL_REPORT"


def add_job(db: Session, job_type: str, payload: dict[str, str], delay_seconds: float = 0) -> None:
    db.add(Job(type=job_type, payload=payload, run_after=now() + timedelta(seconds=delay_seconds)))
