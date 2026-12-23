"""core-worker: background jobs of SAGE Core (SDD 2.2).

It takes jobs from the jobs table. SKIP LOCKED lets several workers run at the
same time without taking the same job twice.
"""

import logging
import signal
import threading
import time
import uuid
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from sage_core.config import WORKER_INTERVAL_SECONDS
from sage_core.db import new_session
from sage_core.jobs import CORRELATE_EXECUTION, NEXT_TEST, POLL_REPORT, REQUEST_REPORT
from sage_core.m06_execution_orchestrator.orchestrator import (
    mark_offline_agents,
    mark_stalled_executions,
    queue_next_test,
)
from sage_core.m07_security_platform_connector.connector import ConnectorError, connector_from_settings
from sage_core.m08_correlation_classification.correlation import correlate
from sage_core.m10_masking_report_client.client import poll_report, request_report
from sage_core.models import Job, now

logger = logging.getLogger("sage_core.worker")
CHECK_SECONDS = 15  # offline agents and stalled tests (SDD 5.3)
MAX_JOB_ATTEMPTS = 5


class NoConnector:
    """Used when WAZUH_URL is missing: every search fails with a clear message."""

    def find_alerts(self, *_args: object) -> list:
        raise ConnectorError("no security platform is configured (WAZUH_URL)")


def _connector():
    try:
        return connector_from_settings()
    except ConnectorError as error:
        logger.warning("%s", error)
        return NoConnector()


def run_job(db: Session, job: Job) -> None:
    ids = {name: uuid.UUID(value) for name, value in job.payload.items()}
    if job.type == NEXT_TEST:
        queue_next_test(db, ids["assessment_id"], ids["agent_id"])
    elif job.type == CORRELATE_EXECUTION:
        correlate(db, ids["execution_id"], _connector())
    elif job.type == REQUEST_REPORT:
        request_report(db, ids["assessment_id"], ids.get("report_id"))
    elif job.type == POLL_REPORT:
        poll_report(db, ids["report_id"])
    else:
        raise ValueError(f"unknown job type {job.type}")


def take_and_run_one_job() -> bool:
    """Returns False when there is nothing to do."""
    with new_session() as db:
        job = db.scalar(
            select(Job)
            .where(Job.status == "QUEUED", Job.run_after <= now())
            .order_by(Job.run_after, Job.job_id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if job is None:
            return False
        job_id, attempts = job.job_id, job.attempts + 1
        try:
            run_job(db, job)
            job.status, job.attempts = "DONE", attempts
            db.commit()  # the job and its result are stored together, or not at all
        except Exception as error:  # noqa: BLE001 - one broken job must not stop the worker
            db.rollback()
            logger.exception("job %s failed (attempt %d)", job_id, attempts)
            db.execute(
                update(Job)
                .where(Job.job_id == job_id)
                .values(
                    status="FAILED" if attempts >= MAX_JOB_ATTEMPTS else "QUEUED",
                    attempts=attempts,
                    last_error=str(error)[:1000],
                    run_after=now() + timedelta(seconds=5 * attempts),
                )
            )
            db.commit()
        return True


def periodic_checks() -> None:
    with new_session() as db:
        mark_offline_agents(db)
        mark_stalled_executions(db)
        db.commit()


def run(stop: threading.Event, interval: float = WORKER_INTERVAL_SECONDS) -> None:
    logger.info("core-worker started")
    next_check = 0.0
    while not stop.is_set():
        try:
            if time.monotonic() >= next_check:
                periodic_checks()
                logger.info("worker alive (database: ok)")
                next_check = time.monotonic() + CHECK_SECONDS
            busy = take_and_run_one_job()
        except SQLAlchemyError as error:
            logger.error("database problem: %s", error)
            busy = False
        if not busy:
            stop.wait(interval)
    logger.info("core-worker stopped")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    run(stop)


if __name__ == "__main__":
    main()
