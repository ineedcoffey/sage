"""M10: reports for users and the preview of the data that leaves SAGE Core (SDD 4.10)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from sage_core.db import get_db
from sage_core.jobs import REQUEST_REPORT, add_job
from sage_core.m02_access_control.router import AdminUser, CurrentUser
from sage_core.m05_assessment_management.router import CurrentAssessment
from sage_core.m10_masking_report_client.document import build_masked_document
from sage_core.m10_masking_report_client.masker import unmask
from sage_core.models import MaskingEntry, Report

router = APIRouter(prefix="/api/v1/assessments/{assessment_id}", tags=["reports"])
Db = Annotated[Session, Depends(get_db)]


@router.get("/reports")
def list_reports(assessment: CurrentAssessment, db: Db) -> list[dict]:
    """Newest first. Pseudonyms are replaced only here, for the user's screen (FR-ANL-42)."""
    key = assessment.assessment_id
    entries = db.scalars(select(MaskingEntry).where(MaskingEntry.assessment_id == key))
    mapping = {entry.pseudonym: entry.original_value for entry in entries}
    reports = db.scalars(select(Report).where(Report.assessment_id == key).order_by(Report.requested_at.desc()))
    fields = ("report_id", "requested_at", "type", "status", "model_name", "prompt_version", "last_error")
    return [
        {field: getattr(report, field) for field in fields}
        | {"content_md": unmask(report.content_md, mapping) if report.content_md else None}
        for report in reports
    ]


@router.post("/reports", status_code=202)
def regenerate_report(assessment: CurrentAssessment, db: Db, user: CurrentUser) -> dict:
    if assessment.status != "COMPLETED":
        raise HTTPException(409, "A report needs a completed assessment.")
    report = Report(assessment_id=assessment.assessment_id, requested_by=user.user_id)
    db.add(report)
    db.flush()
    payload = {"assessment_id": str(assessment.assessment_id), "report_id": str(report.report_id)}
    add_job(db, REQUEST_REPORT, payload)
    db.commit()
    return {"report_id": report.report_id}


@router.get("/masked-preview")
def masked_preview(assessment: CurrentAssessment, db: Db, _: AdminUser) -> dict:
    """Exactly the document that is sent to the Reporting Service (FR-ADM-23)."""
    if assessment.status != "COMPLETED":
        raise HTTPException(409, "The preview needs a completed assessment.")
    return build_masked_document(db, assessment)
