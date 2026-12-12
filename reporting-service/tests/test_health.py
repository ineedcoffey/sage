from fastapi.testclient import TestClient

from sage_reporting.db import database_is_reachable
from sage_reporting.main import app


def _client(database_ok: bool) -> TestClient:
    app.dependency_overrides[database_is_reachable] = lambda: database_ok
    return TestClient(app)


def test_health_ok_when_database_reachable():
    response = _client(True).get("/rs/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_503_when_database_down():
    response = _client(False).get("/rs/v1/health")
    assert response.status_code == 503
    assert response.json()["database"] == "error"


def teardown_function():
    app.dependency_overrides.clear()
