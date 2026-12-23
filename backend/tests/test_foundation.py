import json
import logging
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.logging import JsonFormatter
from app.db import session as db_session
from app.main import create_app


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/test")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173")
    monkeypatch.setenv("APP_NAME", "Krikbuzz Live")
    monkeypatch.setenv("APP_ENV", "test")
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
    get_settings.cache_clear()


def test_unknown_route_returns_404(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404


def test_cors_allows_configured_origin(client: TestClient) -> None:
    response = client.get(
        "/api/health",
        headers={"Origin": "http://localhost:5173"},
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_cors_blocks_unconfigured_origin(client: TestClient) -> None:
    response = client.get(
        "/api/health",
        headers={"Origin": "http://untrusted.example"},
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") is None


def test_settings_requires_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")
    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)
    assert "database_url" in str(exc_info.value)


def test_settings_rejects_invalid_log_level() -> None:
    with pytest.raises(ValidationError) as exc_info:
        Settings(
            _env_file=None,
            database_url="postgresql+psycopg://postgres:postgres@localhost:5432/test",
            jwt_secret_key="test-secret-key-at-least-32-bytes-long",
            log_level="VERBOSE",
        )
    assert "LOG_LEVEL" in str(exc_info.value)


def test_settings_parses_cors_origins_formats() -> None:
    comma_settings = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://postgres:postgres@localhost:5432/test",
        jwt_secret_key="test-secret-key-at-least-32-bytes-long",
        cors_origins="http://localhost:5173, http://127.0.0.1:5173",
    )
    assert comma_settings.cors_origins == ["http://localhost:5173", "http://127.0.0.1:5173"]

    json_settings = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://postgres:postgres@localhost:5432/test",
        jwt_secret_key="test-secret-key-at-least-32-bytes-long",
        cors_origins='["http://localhost:5173","http://localhost:3000"]',
    )
    assert json_settings.cors_origins == ["http://localhost:5173", "http://localhost:3000"]


def test_json_formatter_outputs_structured_json() -> None:
    formatter = JsonFormatter()
    record = logging.LogRecord(
        name="app.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello world",
        args=(),
        exc_info=None,
    )
    record.request_id = "req-123"
    output = formatter.format(record)
    parsed = json.loads(output)
    assert parsed["level"] == "INFO"
    assert parsed["logger"] == "app.test"
    assert parsed["message"] == "hello world"
    assert parsed["request_id"] == "req-123"
    assert "timestamp" in parsed


def test_get_db_closes_session_on_exception(monkeypatch: pytest.MonkeyPatch) -> None:
    mock_session = MagicMock()
    monkeypatch.setattr(db_session, "get_session_factory", lambda: lambda: mock_session)

    gen = db_session.get_db()
    yielded = next(gen)
    assert yielded is mock_session

    with pytest.raises(RuntimeError, match="boom"):
        gen.throw(RuntimeError("boom"))

    mock_session.close.assert_called_once()
