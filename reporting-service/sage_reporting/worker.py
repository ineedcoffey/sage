"""report-worker: writes the reports, so that SAGE Core never waits for the language model."""

import logging
import signal
import threading

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from sage_reporting.db import RsReport, new_session, now
from sage_reporting.generator import generate
from sage_reporting.llm import provider_from_settings

logger = logging.getLogger("sage_reporting.worker")


def run_once() -> bool:
    with new_session() as db:
        report = db.scalar(
            select(RsReport)
            .where(RsReport.status == "PENDING")
            .order_by(RsReport.created_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if report is None:
            return False
        try:
            generate(db, report, provider_from_settings())
            logger.info("report %s ready (%s)", report.report_id, report.type)
        except Exception as error:  # noqa: BLE001 - one broken report must not stop the worker
            logger.exception("report %s failed", report.report_id)
            report.status, report.error, report.completed_at = "FAILED", str(error)[:500], now()
        db.commit()
        return True


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    logger.info("report-worker started (language model: %s)", "on" if provider_from_settings() else "off, template")
    while not stop.is_set():
        try:
            busy = run_once()
        except SQLAlchemyError as error:
            logger.error("database problem: %s", error)
            busy = False
        if not busy:
            stop.wait(1)


if __name__ == "__main__":
    main()
