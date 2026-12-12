"""Health endpoint of core-api: GET /api/v1/health."""

from fastapi import APIRouter, Depends, Response

from sage_core.db import database_is_reachable

router = APIRouter(prefix="/api/v1", tags=["health"])


@router.get("/health")
def health(
    response: Response,
    database_ok: bool = Depends(database_is_reachable),
) -> dict[str, str]:
    if database_ok:
        return {"status": "ok", "database": "ok"}
    response.status_code = 503
    return {"status": "error", "database": "error"}
