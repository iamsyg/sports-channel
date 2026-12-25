from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_db
from app.domain.scoring import Delivery, ExtraType
from app.main import create_app
from app.models import Ball, Innings, Match
from app.services.ball_service import persist_delivery


@pytest.fixture
def ball_client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")
    get_settings.cache_clear()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as db:
        match = Match(
            title="History T20",
            team_a="North",
            team_b="South",
            status="live",
            overs_per_innings=2,
            current_innings_number=1,
        )
        first = Innings(innings_number=1, batting_team="North", bowling_team="South")
        match.innings.append(first)
        db.add(match)
        db.commit()
        ids = (match.id, first.id)

    def override_db():
        with factory() as db:
            yield db

    app = create_app()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    yield client, factory, ids
    client.close()
    engine.dispose()
    get_settings.cache_clear()


def _write(factory, match_id, innings_id, delivery):
    with factory() as db:
        return persist_delivery(
            db,
            match_id=match_id,
            innings_id=innings_id,
            delivery=delivery,
            batter_name="Batter A",
            bowler_name="Bowler B",
            commentary="Delivery recorded",
        )


def test_ball_history_ordering_and_since_filters(ball_client):
    client, factory, (match_id, first_innings_id) = ball_client
    one = _write(factory, match_id, first_innings_id, Delivery(batter_runs=1))
    wide = _write(
        factory,
        match_id,
        first_innings_id,
        Delivery(extra_runs=1, extra_type=ExtraType.WIDE),
    )
    with factory() as db:
        match = db.get(Match, match_id)
        second_innings = Innings(
            innings_number=2,
            batting_team="South",
            bowling_team="North",
        )
        match.innings.append(second_innings)
        match.current_innings_number = 2
        db.commit()
        second_innings_id = second_innings.id

    three = _write(factory, match_id, second_innings_id, Delivery(batter_runs=4))
    assert (one.seq, wide.seq, three.seq) == (1, 2, 3)

    all_balls = client.get(f"/api/matches/{match_id}/balls?since=0")
    assert all_balls.status_code == 200
    payload = all_balls.json()
    assert [ball["seq"] for ball in payload["balls"]] == [1, 2, 3]
    assert payload["balls"][1]["is_legal"] is False
    assert payload["balls"][2]["innings_number"] == 2
    assert payload["balls"][2]["batting_team"] == "South"

    middle = client.get(f"/api/matches/{match_id}/balls?since=1")
    assert [ball["seq"] for ball in middle.json()["balls"]] == [2, 3]
    latest = client.get(f"/api/matches/{match_id}/balls?since=3")
    assert latest.json() == {"balls": []}
    assert client.get(f"/api/matches/{match_id}/balls?since=-1").status_code == 422
    assert client.get(f"/api/matches/{uuid4()}/balls").status_code == 404


def test_ball_and_innings_totals_commit_together(ball_client):
    _, factory, (match_id, innings_id) = ball_client
    _write(factory, match_id, innings_id, Delivery(batter_runs=4))
    _write(factory, match_id, innings_id, Delivery(extra_runs=2, extra_type=ExtraType.BYE))

    with factory() as db:
        innings = db.get(Innings, innings_id)
        balls = list(
            db.scalars(select(Ball).where(Ball.innings_id == innings_id).order_by(Ball.seq))
        )
        assert innings.runs == 6
        assert innings.legal_balls == 2
        assert [ball.seq for ball in balls] == [1, 2]
        assert len({ball.seq for ball in balls}) == 2
        assert sum(ball.runs_off_bat for ball in balls) == 4
        assert sum(ball.extra_runs for ball in balls) == 2


def test_completed_innings_rejects_delivery_without_partial_write(ball_client):
    _, factory, (match_id, innings_id) = ball_client
    for _ in range(12):
        _write(factory, match_id, innings_id, Delivery())

    with factory() as db:
        innings = db.get(Innings, innings_id)
        assert innings.is_completed is True
        before_count = db.scalar(
            select(func.count()).select_from(Ball).where(Ball.match_id == match_id)
        )

    with factory() as db:
        with pytest.raises(ValueError, match="innings is complete"):
            persist_delivery(
                db,
                match_id=match_id,
                innings_id=innings_id,
                delivery=Delivery(),
                batter_name="Batter A",
                bowler_name="Bowler B",
            )
        after_count = db.scalar(
            select(func.count()).select_from(Ball).where(Ball.match_id == match_id)
        )
        assert after_count == before_count == 12
