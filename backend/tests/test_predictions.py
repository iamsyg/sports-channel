from concurrent.futures import ThreadPoolExecutor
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
from app.models.match import Match
from app.models.prediction import Prediction


@pytest.fixture
def prediction_context(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "prediction_test.db"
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
            json={
                "name": "Prediction Fan",
                "email": "predictor@example.com",
                "password": "FanPassword123!",
            },
        ).json()
        with factory() as db:
            match = Match(
                title="Prediction T20",
                team_a="North",
                team_b="South",
                status="live",
                overs_per_innings=20,
                current_innings_number=1,
            )
            db.add(match)
            db.commit()
            match_id = str(match.id)
        yield client, factory, fan, match_id
    app.dependency_overrides.clear()
    engine.dispose()
    get_settings.cache_clear()


def test_prediction_requires_authentication(prediction_context):
    client, _, _, match_id = prediction_context
    response = client.post(
        f"/api/matches/{match_id}/predictions",
        json={"innings": 1, "over": 1, "bucket": "0-5"},
    )
    assert response.status_code == 401


@pytest.mark.parametrize("bucket", ["0-5", "6-10", "11+"])
def test_fan_prediction_is_persisted_and_user_comes_from_token(prediction_context, bucket):
    client, factory, fan, match_id = prediction_context
    response = client.post(
        f"/api/matches/{match_id}/predictions",
        headers={"Authorization": f"Bearer {fan['token']}"},
        json={"innings": 1, "over": 1, "bucket": bucket, "user_id": "spoofed"},
    )
    assert response.status_code == 201
    assert response.json()["bucket"] == bucket
    with factory() as db:
        stored = db.scalar(select(Prediction))
        assert stored is not None
        assert str(stored.user_id) == fan["user"]["id"]


def test_invalid_bucket_and_out_of_range_over_are_rejected(prediction_context):
    client, _, fan, match_id = prediction_context
    headers = {"Authorization": f"Bearer {fan['token']}"}
    invalid_bucket = client.post(
        f"/api/matches/{match_id}/predictions",
        headers=headers,
        json={"innings": 1, "over": 1, "bucket": "5-10"},
    )
    invalid_over = client.post(
        f"/api/matches/{match_id}/predictions",
        headers=headers,
        json={"innings": 1, "over": 21, "bucket": "0-5"},
    )
    assert invalid_bucket.status_code == 422
    assert invalid_over.status_code == 422


def test_duplicate_prediction_returns_conflict(prediction_context):
    client, factory, fan, match_id = prediction_context
    headers = {"Authorization": f"Bearer {fan['token']}"}
    payload = {"innings": 1, "over": 1, "bucket": "0-5"}
    first = client.post(f"/api/matches/{match_id}/predictions", headers=headers, json=payload)
    assert first.status_code == 201
    duplicate = client.post(f"/api/matches/{match_id}/predictions", headers=headers, json=payload)
    assert duplicate.status_code == 409
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(Prediction)) == 1


def test_concurrent_duplicate_requests_leave_one_prediction(prediction_context):
    client, factory, fan, match_id = prediction_context
    headers = {"Authorization": f"Bearer {fan['token']}"}
    payload = {"innings": 1, "over": 2, "bucket": "6-10"}

    def send():
        response = client.post(
            f"/api/matches/{match_id}/predictions", headers=headers, json=payload
        )
        return response.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(lambda _: send(), range(2)))
    assert sorted(statuses) == [201, 409]
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(Prediction)) == 1
