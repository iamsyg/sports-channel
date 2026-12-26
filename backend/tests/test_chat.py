from pathlib import Path
from time import sleep
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker

from alembic import command
from alembic.config import Config
from app.core.config import get_settings
from app.db.session import get_db, get_session_factory
from app.main import create_app
from app.models.chat_message import ChatMessage
from app.models.match import Match
from app.services.chat_rate_limiter import get_redis_client
from app.services.live_connection_manager import LiveConnectionManager


class FakeSlidingWindowRedis:
    def __init__(self):
        self.now_ms = 1_000_000
        self.events: dict[str, list[int]] = {}
        self.available = True

    def eval(self, _script, number_of_keys, key, limit, window_ms, _member):
        if not self.available:
            raise OSError("Redis unavailable")
        assert number_of_keys == 1
        events = [event for event in self.events.get(key, []) if event > self.now_ms - window_ms]
        if len(events) >= limit:
            self.events[key] = events
            return [0, events[0] + window_ms - self.now_ms]
        events.append(self.now_ms)
        self.events[key] = events
        return [1, 0]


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
    redis = FakeSlidingWindowRedis()

    def override_db():
        with factory() as db:
            yield db

    app = create_app()
    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_session_factory] = lambda: factory
    app.dependency_overrides[get_redis_client] = lambda: redis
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
        yield client, factory, fan, match_id, redis
    app.dependency_overrides.clear()
    engine.dispose()
    get_settings.cache_clear()


def test_chat_submission_persists_sender_and_history_survives_reload(chat_context):
    client, factory, fan, match_id, _ = chat_context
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
    client, _, fan, match_id, _ = chat_context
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
    client, _, fan, match_id, _ = chat_context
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


def test_chat_websocket_broadcasts_committed_message_and_history_restores_it(chat_context):
    client, _, fan, match_id, _ = chat_context
    headers = {"Authorization": f"Bearer {fan['token']}"}
    with client.websocket_connect(f"/ws?matchId={match_id}&since=0") as websocket:
        sleep(0.03)
        created = client.post(
            f"/api/matches/{match_id}/chat", headers=headers, json={"text": "Live fan chat"}
        ).json()
        event = websocket.receive_json()

    assert event == {"type": "chat", "message": created}
    assert client.get(f"/api/matches/{match_id}/chat").json() == [created]


def test_chat_rate_limit_allows_five_then_rejects_sixth_and_is_per_user(chat_context):
    client, factory, fan, match_id, redis = chat_context
    path = f"/api/matches/{match_id}/chat"
    fan_headers = {"Authorization": f"Bearer {fan['token']}"}
    accepted = [
        client.post(path, headers=fan_headers, json={"text": f"message {index}"})
        for index in range(5)
    ]
    rejected = client.post(path, headers=fan_headers, json={"text": "sixth message"})

    other_fan = client.post(
        "/api/auth/signup",
        json={"name": "Other Fan", "email": "other@example.com", "password": "FanPassword123!"},
    ).json()
    other_user_message = client.post(
        path,
        headers={"Authorization": f"Bearer {other_fan['token']}"},
        json={"text": "separate user window"},
    )

    assert [response.status_code for response in accepted] == [201] * 5
    assert rejected.status_code == 429
    assert rejected.headers["retry-after"] == "10"
    assert other_user_message.status_code == 201
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(ChatMessage)) == 6

    redis.now_ms += 10_001
    after_window = client.post(path, headers=fan_headers, json={"text": "window reset"})
    assert after_window.status_code == 201


def test_chat_rate_limit_fails_closed_when_redis_is_unavailable(chat_context):
    client, _, fan, match_id, redis = chat_context
    redis.available = False
    response = client.post(
        f"/api/matches/{match_id}/chat",
        headers={"Authorization": f"Bearer {fan['token']}"},
        json={"text": "cannot bypass limiter"},
    )
    assert response.status_code == 503
    assert response.headers["retry-after"] == "2"
    assert client.get(f"/api/matches/{match_id}/chat").json() == []


def test_chat_broadcast_is_match_scoped_and_failed_client_does_not_block_others():
    manager = LiveConnectionManager()
    match_id = uuid4()
    other_match_id = uuid4()

    class RecordingWebSocket:
        def __init__(self, fails=False):
            self.events = []
            self.fails = fails

        async def accept(self):
            pass

        async def send_json(self, event):
            if self.fails:
                raise RuntimeError("client disconnected")
            self.events.append(event)

    async def exercise():
        recipient = RecordingWebSocket()
        failing = RecordingWebSocket(fails=True)
        other_match = RecordingWebSocket()
        replaying = RecordingWebSocket()
        await manager.begin_replay(match_id, recipient, since=0)
        await manager.finish_replay(match_id, recipient, [])
        await manager.begin_replay(match_id, failing, since=0)
        await manager.finish_replay(match_id, failing, [])
        await manager.begin_replay(other_match_id, other_match, since=0)
        await manager.finish_replay(other_match_id, other_match, [])
        await manager.begin_replay(match_id, replaying, since=0)
        event = {"type": "chat", "message": {"match_id": str(match_id), "id": "message-1"}}
        await manager._broadcast_chat(match_id, event)
        assert replaying.events == []
        await manager.finish_replay(match_id, replaying, [])
        assert recipient.events == [event]
        assert replaying.events == [event]
        assert other_match.events == []

    import asyncio

    asyncio.run(exercise())
