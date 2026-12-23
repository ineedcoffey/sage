"""Without a login or agent credentials, nothing is answered (SEC-03)."""

import uuid

import pytest
from fastapi.testclient import TestClient

from sage_core.db import get_db
from sage_core.main import app


class EmptyDatabase:
    """Stands in for a database without users, sessions and agents."""

    def get(self, *_args, **_kwargs):
        return None


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = EmptyDatabase
    yield TestClient(app)  # without "with": the catalog import at start needs a real database
    app.dependency_overrides.clear()


OPEN = {"/api/v1/health", "/api/v1/setup", "/api/v1/setup/admin", "/api/v1/auth/login", "/api/v1/auth/logout",
        "/agent/v1/enroll"}  # fmt: skip


def test_every_other_endpoint_needs_credentials(client):
    checked = 0
    for path, operations in app.openapi()["paths"].items():
        if path in OPEN:
            continue
        address = path
        for name in ("agent_id", "assessment_id", "execution_id", "test_guid"):
            address = address.replace("{" + name + "}", str(uuid.uuid4()))
        for method in operations:
            answer = client.request(method, address, headers={"X-Evidence-SHA256": "0"})
            assert answer.status_code == 401, f"{method} {path}: {answer.status_code}"
            checked += 1
    assert checked >= 20
