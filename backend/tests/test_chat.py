from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker

from alembic import command
from alembic.config import Config
from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
from app.models.chat_message import ChatMessage
from app.models.match import Match


@pytest.fixture
def chat_context(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "chat_test.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    get_settings.cache_clear()
    backend_dir = Path(__file__).resolve().parent.parent
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override_db():
        with factory() as db:
            yield db

    app = create_app()
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        fan = client.post(
            "/api/auth/signup",
            json={"name": "Chat Fan", "email": "chat@example.com", "password": "FanPassword123!"},
        ).json()
        with factory() as db:
            match = Match(title="Chat T20", team_a="North", team_b="South", status="live")
            db.add(match)
            db.commit()
            match_id = str(match.id)
        yield client, factory, fan, match_id
    app.dependency_overrides.clear()
    engine.dispose()
    get_settings.cache_clear()


def test_chat_submission_persists_sender_and_history_survives_reload(chat_context):
    client, factory, fan, match_id = chat_context
    response = client.post(
        f"/api/matches/{match_id}/chat",
        headers={"Authorization": f"Bearer {fan['token']}"},
        json={"text": "  Great over!  ", "user_id": "spoofed"},
    )
    assert response.status_code == 201
    created = response.json()
    assert created["text"] == "Great over!"
    assert created["sender_name"] == "Chat Fan"
    assert created["user_id"] == fan["user"]["id"]

    # A separate history request represents reopening/reloading the match page.
    history = client.get(f"/api/matches/{match_id}/chat")
    assert history.status_code == 200
    assert [message["id"] for message in history.json()] == [created["id"]]
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(ChatMessage)) == 1


def test_chat_rejects_unauthenticated_empty_and_oversized_messages(chat_context):
    client, _, fan, match_id = chat_context
    path = f"/api/matches/{match_id}/chat"
    unauthenticated = client.post(path, json={"text": "Hello"})
    empty = client.post(
        path,
        headers={"Authorization": f"Bearer {fan['token']}"},
        json={"text": "   "},
    )
    oversized = client.post(
        path,
        headers={"Authorization": f"Bearer {fan['token']}"},
        json={"text": "x" * 1001},
    )
    assert unauthenticated.status_code == 401
    assert empty.status_code == 422
    assert oversized.status_code == 422


def test_chat_history_limit_is_bounded_and_missing_match_is_not_found(chat_context):
    client, _, fan, match_id = chat_context
    headers = {"Authorization": f"Bearer {fan['token']}"}
    for text in ["first", "second", "third"]:
        response = client.post(
            f"/api/matches/{match_id}/chat", headers=headers, json={"text": text}
        )
        assert response.status_code == 201
    limited = client.get(f"/api/matches/{match_id}/chat?limit=2")
    limited_ids = {message["id"] for message in limited.json()}
    all_messages = client.get(f"/api/matches/{match_id}/chat?limit=100").json()
    assert limited_ids == {message["id"] for message in all_messages[-2:]}
    assert client.get("/api/matches/00000000-0000-0000-0000-000000000000/chat").status_code == 404
    assert (
        client.post(
            "/api/matches/00000000-0000-0000-0000-000000000000/chat",
            headers=headers,
            json={"text": "Hello"},
        ).status_code
        == 404
    )
