from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import main
from app.core.config import get_settings
from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.models import Innings, Match, User
from app.services.match_service import DEMO_MATCH_ID, seed_demo_match


@pytest.fixture
def match_database(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")
    get_settings.cache_clear()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override_db():
        with factory() as db:
            yield db

    app = create_app()
    app.dependency_overrides[get_db] = override_db
    # Without a context manager, the test controls the seed state.
    client = TestClient(app)
    yield client, factory
    client.close()
    engine.dispose()
    get_settings.cache_clear()


def test_match_list_and_detail(match_database):
    client, factory = match_database
    with factory() as db:
        other = Match(title="Friday T20", team_a="North", team_b="South", status="scheduled")
        db.add(other)
        db.commit()
        other_id = str(other.id)

    response = client.get("/api/matches")
    assert response.status_code == 200
    matches = response.json()
    assert any(match["id"] == other_id for match in matches)
    detail = client.get(f"/api/matches/{other_id}")
    assert detail.status_code == 200
    assert detail.json()["title"] == "Friday T20"
    assert client.get(f"/api/matches/{uuid4()}").status_code == 404


def test_demo_seed_is_idempotent(match_database):
    _, factory = match_database
    with factory() as db:
        seed_demo_match(db)
        seed_demo_match(db)
        assert (
            db.scalar(select(func.count()).select_from(Match).where(Match.id == DEMO_MATCH_ID)) == 1
        )
        assert (
            db.scalar(
                select(func.count()).select_from(Innings).where(Innings.match_id == DEMO_MATCH_ID)
            )
            == 1
        )


def test_empty_match_list(match_database):
    client, _ = match_database
    assert client.get("/api/matches").json() == []


def test_match_pause_requires_admin_and_persists_state(match_database):
    client, factory = match_database
    with factory() as db:
        seed_demo_match(db)
        fan = User(
            email="fan@example.test",
            display_name="Fan",
            password_hash="unused",
            role="fan",
        )
        admin = User(
            email="admin@example.test",
            display_name="Admin",
            password_hash="unused",
            role="admin",
        )
        db.add_all([fan, admin])
        db.commit()
        fan_token = create_access_token(str(fan.id), "fan")
        admin_token = create_access_token(str(admin.id), "admin")

    path = f"/api/matches/{DEMO_MATCH_ID}/pause"
    assert client.patch(path, json={"paused": True}).status_code == 401
    assert client.patch(
        path,
        json={"paused": True},
        headers={"Authorization": f"Bearer {fan_token}"},
    ).status_code == 403
    response = client.patch(
        path,
        json={"paused": True},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    assert response.json()["is_paused"] is True
    with factory() as db:
        assert db.get(Match, DEMO_MATCH_ID).is_paused is True


def test_startup_seeds_once(match_database, monkeypatch):
    _, factory = match_database
    monkeypatch.setattr(main, "get_session_factory", lambda: factory)
    for _ in range(2):
        app = create_app()

        def override_db():
            with factory() as db:
                yield db

        app.dependency_overrides[get_db] = override_db
        with TestClient(app) as client:
            matches = client.get("/api/matches").json()
            assert len(matches) == 1
            assert matches[0]["id"] == str(DEMO_MATCH_ID)
