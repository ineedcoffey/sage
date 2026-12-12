"""core-api: the FastAPI application for the web interface (/api/v1) and agents (/agent/v1)."""

from fastapi import FastAPI

from sage_core import __version__
from sage_core.health import router as health_router
from sage_core.m03_agent_management.router import router as agent_router

app = FastAPI(
    title="SAGE Core API",
    version=__version__,
    description="Running skeleton of SAGE Core. See docs/SENG491_Group19_SDD.pdf, Section 4.14.",
)

app.include_router(health_router)
app.include_router(agent_router)
