"""report-api: REST API of the Reporting Service (/rs/v1, SDD Table 32)."""

from fastapi import APIRouter, Depends, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

from sage_reporting import __version__
from sage_reporting.config import CORS_ORIGINS
from sage_reporting.db import database_is_reachable

app = FastAPI(
    title="SAGE Reporting Service API",
    version=__version__,
    description="Running skeleton of the Reporting Service (M13).",
)

if CORS_ORIGINS:
    # Only for the skeleton web page that shows the health card. In production
    # only SAGE Core calls this service, with an API key (SW-04).
    app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["GET"])

router = APIRouter(prefix="/rs/v1", tags=["health"])


@router.get("/health")
def health(
    response: Response,
    database_ok: bool = Depends(database_is_reachable),
) -> dict[str, str]:
    if database_ok:
        return {"status": "ok", "database": "ok"}
    response.status_code = 503
    return {"status": "error", "database": "error"}


app.include_router(router)
