"""core-api: the FastAPI application for the web interface (/api/v1) and agents (/agent/v1)."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from sage_core import __version__
from sage_core.config import CATALOG_DIR
from sage_core.db import new_session
from sage_core.health import router as health_router
from sage_core.m02_access_control.router import router as access_router
from sage_core.m03_agent_management.router import agent_router, user_router
from sage_core.m04_test_catalog.loader import import_catalog
from sage_core.m04_test_catalog.router import router as catalog_router
from sage_core.m05_assessment_management.router import router as assessment_router
from sage_core.m09_results_metrics.router import router as results_router
from sage_core.m10_masking_report_client.router import router as report_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    logging.basicConfig(level=logging.INFO)
    with new_session() as db:
        import_catalog(db, CATALOG_DIR)
    yield


app = FastAPI(
    title="SAGE Core API",
    version=__version__,
    description="MVP of SAGE Core. See docs/SENG491_Group19_SDD.pdf, Section 4.14.",
    lifespan=lifespan,
)

for router in (
    health_router, access_router, user_router, agent_router, catalog_router, assessment_router, results_router,
    report_router,
):  # fmt: skip
    app.include_router(router)
