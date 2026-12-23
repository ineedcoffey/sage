"""Sends masked results to the Reporting Service and fetches the report (SDD 5.10)."""

import uuid

import httpx
from sqlalchemy.orm import Session

from sage_core.config import REPORTING_API_KEY, REPORTING_URL
from sage_core.jobs import POLL_REPORT, REQUEST_REPORT, add_job
from sage_core.m10_masking_report_client.document import build_masked_document
from sage_core.models import Assessment, Report

RETRY_SECONDS = 600  # AVL-03: every 10 minutes for up to 24 hours
MAX_ATTEMPTS = 144
POLL_SECONDS = 2


def _client() -> httpx.Client:
    if not REPORTING_URL:
        raise httpx.ConnectError("no Reporting Service is configured (REPORTING_URL)")
    return httpx.Client(base_url=REPORTING_URL, headers={"X-API-Key": REPORTING_API_KEY}, timeout=30)


def request_report(db: Session, assessment_id: uuid.UUID, report_id: uuid.UUID | None) -> None:
    assessment = db.get(Assessment, assessment_id)
    if assessment is None or assessment.status != "COMPLETED":
        return
    report = db.get(Report, report_id) if report_id else None
    if report is None:
        report = Report(assessment_id=assessment_id)
        db.add(report)
        db.flush()
    report.attempts += 1
    document = build_masked_document(db, assessment)
    try:
        with _client() as client:
            answer = client.post("/rs/v1/results", json=document)
            answer.raise_for_status()
            report.remote_report_id = uuid.UUID(answer.json()["report_id"])
    except httpx.HTTPError as error:
        report.last_error = f"Reporting Service not available: {error}"[:500]
        if report.attempts >= MAX_ATTEMPTS:
            report.status = "FAILED"
            return
        payload = {"assessment_id": str(assessment_id), "report_id": str(report.report_id)}
        add_job(db, REQUEST_REPORT, payload, RETRY_SECONDS)
        return
    report.last_error = None
    add_job(db, POLL_REPORT, {"report_id": str(report.report_id)}, POLL_SECONDS)


def poll_report(db: Session, report_id: uuid.UUID) -> None:
    report = db.get(Report, report_id)
    if report is None or report.status != "PENDING":
        return
    try:
        with _client() as client:
            answer = client.get(f"/rs/v1/reports/{report.remote_report_id}")
            answer.raise_for_status()
            data = answer.json()
    except httpx.HTTPError as error:
        report.last_error = str(error)[:500]
        add_job(db, POLL_REPORT, {"report_id": str(report_id)}, 30)
        return
    if data["status"] == "PENDING":
        add_job(db, POLL_REPORT, {"report_id": str(report_id)}, POLL_SECONDS)
        return
    report.status = data["status"]
    report.type = data["type"]
    report.model_name = data["model_name"]
    report.prompt_version = data["prompt_version"]
    report.content_md = data["content_md"]  # still with pseudonyms
    report.last_error = data["error"]
