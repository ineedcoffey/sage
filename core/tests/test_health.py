from fastapi.testclient import TestClient

from sage_core.db import database_is_reachable
from sage_core.main import app


def _client(database_ok: bool) -> TestClient:
    app.dependency_overrides[database_is_reachable] = lambda: database_ok
    return TestClient(app)


def test_health_ok_when_database_reachable():
    response = _client(True).get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_503_when_database_down():
    response = _client(False).get("/api/v1/health")
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "error"}


def teardown_function():
    app.dependency_overrides.clear()
