import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db import session as db_session
from app.main import create_app


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/test")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
    get_settings.cache_clear()


def test_health_exact_contract(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert list(response.json().keys()) == ["status"]


def test_health_independent_of_db_and_ai(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_db() -> None:
        raise RuntimeError("Database unreachable")

    monkeypatch.setattr(db_session, "verify_db_connection", fail_db)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_rejects_post(client: TestClient) -> None:
    response = client.post("/api/health")
    assert response.status_code == 405


def test_temporary_foundation_ping_removed(client: TestClient) -> None:
    response = client.get("/api/v1/foundation-ping")
    assert response.status_code == 404
