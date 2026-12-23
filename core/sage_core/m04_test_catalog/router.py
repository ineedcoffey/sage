"""M4 Test Catalog: the tests that SAGE may run (SDD 4.4)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from sage_core.db import get_db
from sage_core.m02_access_control.router import AdminUser, CurrentUser
from sage_core.models import Test

router = APIRouter(prefix="/api/v1/tests", tags=["test catalog"])
Db = Annotated[Session, Depends(get_db)]


class EnabledIn(BaseModel):
    enabled: bool


def describe(test: Test) -> dict:
    """The part of a test that every screen shows."""
    return {
        "test_guid": test.test_guid,
        "name": test.name,
        "technique_id": test.technique_id,
        "technique_name": test.technique.name,
        "tactics": [tactic.name for tactic in test.technique.tactics],
    }


@router.get("")
def list_tests(db: Db, _: CurrentUser) -> list[dict]:
    fields = ("description", "executor", "requires_admin", "cleanup_defined", "expected_evidence",
              "est_run_time_s", "available", "enabled", "catalog_version")  # fmt: skip
    tests = db.scalars(select(Test).order_by(Test.technique_id, Test.name))
    return [describe(test) | {field: getattr(test, field) for field in fields} for test in tests]


@router.patch("/{test_guid}", status_code=204)
def set_enabled(test_guid: uuid.UUID, data: EnabledIn, db: Db, _: AdminUser) -> None:
    test = db.get(Test, test_guid)
    if test is None:
        raise HTTPException(404, "Test not found.")
    test.enabled = data.enabled
    db.commit()
