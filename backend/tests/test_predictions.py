from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker

from alembic import command
from alembic.config import Config
from app.core.config import get_settings
from app.db.session import get_db
from app.domain.scoring import Delivery, ExtraType
from app.main import create_app
from app.models.ball import Ball
from app.models.innings import Innings
from app.models.match import Match
from app.models.prediction import Prediction
from app.services.ball_service import persist_delivery
from app.services.prediction_scoring_service import (
    bucket_for_runs,
    points_for_prediction,
    score_completed_over,
)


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
            match.innings.append(
                Innings(
                    cycle_number=1,
                    innings_number=1,
                    batting_team="North",
                    bowling_team="South",
                )
            )
            db.add(match)
            db.commit()
            match_id = str(match.id)
        yield client, factory, fan, match_id
    app.dependency_overrides.clear()
    engine.dispose()
    get_settings.cache_clear()


def _record_delivery(
    factory, match_id: str, delivery: Delivery | None = None
) -> None:
    with factory() as db:
        innings = db.scalar(
            select(Innings).where(
                Innings.match_id == UUID(match_id),
                Innings.cycle_number == 1,
                Innings.innings_number == 1,
            )
        )
        assert innings is not None
        persist_delivery(
            db,
            match_id=UUID(match_id),
            innings_id=innings.id,
            delivery=delivery or Delivery(),
            batter_name="Batter",
            bowler_name="Bowler",
        )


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


@pytest.mark.parametrize("extra_type", [ExtraType.WIDE, ExtraType.NO_BALL])
def test_next_over_window_advances_on_wide_or_no_ball_and_rejects_stale_target(
    prediction_context, extra_type
):
    client, factory, fan, match_id = prediction_context
    window_url = f"/api/matches/{match_id}/predictions/window"
    first_window = client.get(window_url).json()
    assert first_window["is_open"] is True
    assert first_window["over"] == 1

    # Six legal deliveries complete over 1. Over 2 is the only eligible target.
    for _ in range(6):
        _record_delivery(factory, match_id)
    second_window = client.get(window_url).json()
    assert second_window["is_open"] is True
    assert second_window["over"] == 2

    headers = {"Authorization": f"Bearer {fan['token']}"}
    current_over = client.post(
        f"/api/matches/{match_id}/predictions",
        headers=headers,
        json={"cycle_number": 1, "innings": 1, "over": 1, "bucket": "0-5"},
    )
    future_over = client.post(
        f"/api/matches/{match_id}/predictions",
        headers=headers,
        json={"cycle_number": 1, "innings": 1, "over": 3, "bucket": "0-5"},
    )
    assert current_over.status_code == 409
    assert future_over.status_code == 409
    assert "next upcoming over (2)" in future_over.json()["detail"]

    # The first illegal delivery starts over 2 but does not advance legal balls.
    _record_delivery(factory, match_id, Delivery(extra_runs=1, extra_type=extra_type))
    with factory() as db:
        innings = db.scalar(
            select(Innings).where(
                Innings.match_id == UUID(match_id),
                Innings.cycle_number == 1,
                Innings.innings_number == 1,
            )
        )
        assert innings is not None
        assert innings.legal_balls == 6

    next_window = client.get(window_url).json()
    assert next_window["is_open"] is True
    assert next_window["over"] == 3
    response = client.post(
        f"/api/matches/{match_id}/predictions",
        headers=headers,
        json={
            "cycle_number": 1,
            "innings": 1,
            "over": 2,
            "bucket": "6-10",
            "client_time": "2000-01-01T00:00:00Z",
        },
    )
    assert response.status_code == 409
    assert "window for over 2 has closed" in response.json()["detail"]


def test_concurrent_duplicate_requests_leave_one_prediction(prediction_context):
    client, factory, fan, match_id = prediction_context
    headers = {"Authorization": f"Bearer {fan['token']}"}
    payload = {"innings": 1, "over": 1, "bucket": "6-10"}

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


def test_submission_racing_first_delivery_resolves_on_database_boundary(prediction_context):
    client, factory, fan, match_id = prediction_context
    barrier = Barrier(2)
    headers = {"Authorization": f"Bearer {fan['token']}"}
    payload = {"cycle_number": 1, "innings": 1, "over": 1, "bucket": "0-5"}

    def submit():
        barrier.wait()
        return client.post(
            f"/api/matches/{match_id}/predictions", headers=headers, json=payload
        ).status_code

    def start_over():
        barrier.wait()
        with factory() as db:
            innings = db.scalar(
                select(Innings).where(
                    Innings.match_id == UUID(match_id),
                    Innings.cycle_number == 1,
                    Innings.innings_number == 1,
                )
            )
            assert innings is not None
            persist_delivery(
                db,
                match_id=UUID(match_id),
                innings_id=innings.id,
                delivery=Delivery(),
                batter_name="Batter",
                bowler_name="Bowler",
            )

    with ThreadPoolExecutor(max_workers=2) as executor:
        submit_result = executor.submit(submit)
        delivery_result = executor.submit(start_over)
        status_code = submit_result.result(timeout=10)
        delivery_result.result(timeout=10)

    assert status_code in {201, 409}
    with factory() as db:
        prediction_count = db.scalar(select(func.count()).select_from(Prediction))
        ball_count = db.scalar(select(func.count()).select_from(Ball))
    assert ball_count == 1
    assert prediction_count == (1 if status_code == 201 else 0)


@pytest.mark.parametrize(
    ("runs", "expected"),
    [(0, "0-5"), (5, "0-5"), (6, "6-10"), (10, "6-10"), (11, "11+")],
)
def test_actual_run_bucket_boundaries(runs, expected):
    assert bucket_for_runs(runs) == expected


@pytest.mark.parametrize(
    ("predicted", "actual", "points"),
    [
        ("0-5", "0-5", 10),
        ("0-5", "6-10", 3),
        ("0-5", "11+", 0),
        ("6-10", "0-5", 3),
        ("6-10", "6-10", 10),
        ("6-10", "11+", 3),
        ("11+", "0-5", 0),
        ("11+", "6-10", 3),
        ("11+", "11+", 10),
    ],
)
def test_prediction_points_for_exact_adjacent_and_other_buckets(predicted, actual, points):
    assert points_for_prediction(predicted, actual) == points


def test_over_completion_scoring_is_idempotent_and_leaderboard_matches_records(
    prediction_context,
):
    client, factory, first_fan, match_id = prediction_context
    bob = client.post(
        "/api/auth/signup",
        json={"name": "Bob", "email": "bob@example.com", "password": "FanPassword123!"},
    ).json()
    cara = client.post(
        "/api/auth/signup",
        json={"name": "Cara", "email": "cara@example.com", "password": "FanPassword123!"},
    ).json()
    predictions = [
        (first_fan, "0-5"),
        (bob, "6-10"),
        (cara, "11+"),
    ]
    for fan, bucket in predictions:
        response = client.post(
            f"/api/matches/{match_id}/predictions",
            headers={"Authorization": f"Bearer {fan['token']}"},
            json={"cycle_number": 1, "innings": 1, "over": 1, "bucket": bucket},
        )
        assert response.status_code == 201

    for runs in [1, 1, 1, 1, 1]:
        _record_delivery(factory, match_id, Delivery(batter_runs=runs))
    with factory() as db:
        stored = db.scalar(
            select(Prediction).where(Prediction.user_id == UUID(first_fan["user"]["id"]))
        )
        assert stored is not None
        assert stored.points is None
        assert score_completed_over(
            db,
            match_id=UUID(match_id),
            cycle_number=1,
            innings_number=1,
            over=1,
        ) == 0

    _record_delivery(factory, match_id, Delivery(batter_runs=3))
    with factory() as db:
        stored = db.scalar(
            select(Prediction).where(Prediction.user_id == UUID(first_fan["user"]["id"]))
        )
        assert stored is not None
        assert (stored.actual_runs, stored.actual_bucket, stored.points) == (8, "6-10", 3)
        assert stored.scored_at is not None
        assert score_completed_over(
            db,
            match_id=UUID(match_id),
            cycle_number=1,
            innings_number=1,
            over=1,
        ) == 0

    leaderboard_response = client.get(f"/api/matches/{match_id}/leaderboard")
    assert leaderboard_response.status_code == 200
    entries = leaderboard_response.json()["entries"]
    assert [(entry["rank"], entry["fan_name"], entry["points"]) for entry in entries] == [
        (1, "Bob", 10),
        (2, "Cara", 3),
        (3, "Prediction Fan", 3),
    ]
    with factory() as db:
        stored_points = sum(
            prediction.points or 0 for prediction in db.scalars(select(Prediction)).all()
        )
    assert sum(entry["points"] for entry in entries) == stored_points

    own_response = client.get(
        f"/api/matches/{match_id}/predictions/me",
        headers={"Authorization": f"Bearer {first_fan['token']}"},
    )
    own_prediction = own_response.json()[0]
    assert own_prediction["actual_bucket"] == "6-10"
    assert own_prediction["points"] == 3
