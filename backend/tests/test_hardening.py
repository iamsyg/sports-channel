import json

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.core.logging import JsonFormatter
from app.db.base import Base
from app.main import create_app


def _client(monkeypatch) -> TestClient:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/test")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    get_settings.cache_clear()
    import app.main

    monkeypatch.setattr(
        app.main,
        "seed_demo_match",
        lambda _db: (_ for _ in ()).throw(SQLAlchemyError("test skips database startup")),
    )
    return TestClient(create_app())


def test_request_id_is_preserved_and_returned(monkeypatch) -> None:
    with _client(monkeypatch) as client:
        response = client.get("/api/health", headers={"X-Request-ID": "check.25-1"})
    assert response.status_code == 200
    assert response.headers["x-request-id"] == "check.25-1"
    get_settings.cache_clear()


def test_invalid_request_id_is_replaced(monkeypatch) -> None:
    with _client(monkeypatch) as client:
        response = client.get("/api/health", headers={"X-Request-ID": "bad id\nsecret"})
    assert response.status_code == 200
    assert len(response.headers["x-request-id"]) == 32
    get_settings.cache_clear()


def test_metrics_endpoint_contract(monkeypatch) -> None:
    with _client(monkeypatch) as client:
        response = client.get("/api/health/metrics")
    assert response.status_code == 200
    assert {
        "live_connections",
        "broadcast_count",
        "broadcast_last_ms",
        "replay_last_size",
        "simulator_lag_last_ms",
        "ai_call_count",
        "ai_latency_last_ms",
    } <= response.json().keys()
    get_settings.cache_clear()


def test_json_formatter_does_not_include_unprovided_secrets() -> None:
    import logging

    record = logging.LogRecord("test", logging.INFO, "", 0, "request complete", (), None)
    rendered = JsonFormatter().format(record)
    assert json.loads(rendered)["message"] == "request complete"
    assert "api_key" not in rendered
    assert "secret" not in rendered


def test_required_http_contracts_are_documented(monkeypatch) -> None:
    with _client(monkeypatch) as client:
        paths = client.get("/openapi.json").json()["paths"]
    assert "/api/health" in paths
    assert "/api/health/metrics" in paths
    assert "/api/matches/{match_id}/balls" in paths
    assert "/api/matches/{match_id}/predictions" in paths
    assert "/api/matches/{match_id}/chat" in paths
    get_settings.cache_clear()


def test_ball_replay_query_uses_match_innings_sequence_index() -> None:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with engine.connect() as connection:
        plan = connection.execute(
            text(
                "EXPLAIN QUERY PLAN SELECT match_id, ball_seq FROM ball_commentaries "
                "WHERE status = :status ORDER BY created_at, match_id, ball_seq"
            ),
            {"status": "pending"},
        ).all()
    assert any("ix_ball_commentaries_status_created_match" in str(row) for row in plan)
    engine.dispose()
