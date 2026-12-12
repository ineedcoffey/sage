"""core-worker: background jobs of SAGE Core (SDD 2.2).

In the running skeleton it only proves that it is alive. Later it will take
jobs from the job table (SELECT ... FOR UPDATE SKIP LOCKED).
"""

import logging
import signal
import threading

from sage_core.config import WORKER_INTERVAL_SECONDS
from sage_core.db import database_is_reachable

logger = logging.getLogger("sage_core.worker")


def run(stop: threading.Event, interval: float = WORKER_INTERVAL_SECONDS) -> None:
    logger.info("core-worker started (interval %.0f s)", interval)
    while not stop.is_set():
        database = "ok" if database_is_reachable() else "unreachable"
        logger.info("worker alive (database: %s)", database)
        stop.wait(interval)
    logger.info("core-worker stopped")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    run(stop)


if __name__ == "__main__":
    main()
