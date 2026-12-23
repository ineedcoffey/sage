"""report-api: REST API of the Reporting Service (/rs/v1, SDD Table 32)."""

import secrets
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Response
from sqlalchemy.orm import Session

from sage_reporting import __version__
from sage_reporting.config import REPORTING_API_KEY
from sage_reporting.db import MaskedResult, RsReport, database_is_reachable, get_db
from sage_reporting.schemas import MaskedResults

app = FastAPI(
    title="SAGE Reporting Service API",
    version=__version__,
    description="Writes reports from masked results (M13). It never receives raw logs or original names.",
)
Db = Annotated[Session, Depends(get_db)]


def check_api_key(x_api_key: Annotated[str, Header()] = "") -> None:
    """Every request carries the API key (SW-04). Without a configured key, nothing is accepted."""
    if not REPORTING_API_KEY or not secrets.compare_digest(x_api_key.encode(), REPORTING_API_KEY.encode()):
        raise HTTPException(401, "The API key is missing or wrong.")


health_router = APIRouter(prefix="/rs/v1", tags=["health"])
router = APIRouter(prefix="/rs/v1", tags=["reports"], dependencies=[Depends(check_api_key)])


@health_router.get("/health")
def health(
    response: Response,
    database_ok: bool = Depends(database_is_reachable),
) -> dict[str, str]:
    if database_ok:
        return {"status": "ok", "database": "ok"}
    response.status_code = 503
    return {"status": "error", "database": "error"}


@router.post("/results", status_code=202)
def submit_results(data: MaskedResults, db: Db) -> dict[str, uuid.UUID]:
    result = MaskedResult(
        pseudo_assessment_id=data.assessment.pseudo_id,
        schema_version=data.schema_version,
        document=data.model_dump(mode="json"),
    )
    report = RsReport(result=result)
    db.add(report)
    db.commit()
    return {"result_id": result.result_id, "report_id": report.report_id}


@router.get("/reports/{report_id}")
def show_report(report_id: uuid.UUID, db: Db) -> dict:
    report = db.get(RsReport, report_id)
    if report is None:
        raise HTTPException(404, "Report not found.")
    fields = ("report_id", "type", "status", "model_name", "prompt_version", "content_md", "error")
    return {field: getattr(report, field) for field in fields}


@router.delete("/results/{result_id}", status_code=204)
def delete_results(result_id: uuid.UUID, db: Db) -> None:
    """Deletes the masked results together with their reports (DB-05)."""
    if result := db.get(MaskedResult, result_id):
        db.delete(result)
        db.commit()


app.include_router(health_router)
app.include_router(router)
