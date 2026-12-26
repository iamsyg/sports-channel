from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.domain.scoring import Delivery, ExtraType, WicketType
from app.main import create_app
from app.models import Innings, Match
from app.services.ball_service import persist_delivery


@pytest.fixture
def ask_match_context():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as db:
        match = Match(
            title="Ask Match T20",
            team_a="North Stars",
            team_b="South Sharks",
            status="live",
            overs_per_innings=20,
            current_innings_number=1,
            current_cycle_number=1,
        )
        innings = Innings(
            cycle_number=1,
            innings_number=1,
            batting_team="North Stars",
            bowling_team="South Sharks",
        )
        match.innings.append(innings)
        db.add(match)
        db.commit()
        match_id, innings_id = match.id, innings.id

    def override_db():
        with factory() as db:
            yield db

    app = create_app()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    yield client, factory, match_id, innings_id
    client.close()
    engine.dispose()


def _record(factory, match_id, innings_id, *, batter, delivery, wicket=False):
    with factory() as db:
        return persist_delivery(
            db,
            match_id=match_id,
            innings_id=innings_id,
            delivery=Delivery(
                batter_runs=delivery[0],
                extra_runs=delivery[1],
                extra_type=delivery[2],
                is_wicket=wicket,
                wicket_type=WicketType.BOWLED if wicket else None,
            ),
            batter_name=batter,
            bowler_name="Bowler One",
        )


def _seed_first_over(factory, match_id, innings_id):
    deliveries = [
        ("Avery", (4, 0, None), False),
        ("Blake", (4, 0, None), False),
        ("Avery", (1, 1, ExtraType.NO_BALL), False),
        ("Casey", (0, 1, ExtraType.WIDE), False),
        ("Casey", (0, 0, None), True),
        ("Casey", (0, 0, None), False),
        ("Casey", (0, 0, None), False),
        ("Blake", (1, 0, None), False),
    ]
    for batter, delivery, wicket in deliveries:
        _record(factory, match_id, innings_id, batter=batter, delivery=delivery, wicket=wicket)


def test_supported_answers_are_calculated_from_ball_rows(ask_match_context):
    client, factory, match_id, innings_id = ask_match_context
    _seed_first_over(factory, match_id, innings_id)
    endpoint = f"/api/matches/{match_id}/ask/data"

    top_scorer = client.post(endpoint, json={"question": "Who is the top scorer?"}).json()
    assert top_scorer["supported"] is True
    assert top_scorer["intent"] == "top_scorer"
    assert [fact["value"] for fact in top_scorer["facts"] if fact["key"].endswith("_name")] == [
        "Avery",
        "Blake",
    ]
    assert [
        fact["value"] for fact in top_scorer["facts"] if fact["key"].endswith("_runs")
    ] == [5, 5]

    team_total = client.post(
        endpoint, json={"question": "How many runs have North Stars scored?"}
    ).json()
    assert team_total["intent"] == "team_total"
    assert next(fact["value"] for fact in team_total["facts"] if fact["key"] == "team_total") == 12

    wickets = client.post(endpoint, json={"question": "How many wickets have fallen?"}).json()
    assert next(fact["value"] for fact in wickets["facts"] if fact["key"] == "wickets") == 1

    run_rate = client.post(endpoint, json={"question": "What is the current run rate?"}).json()
    assert next(fact["value"] for fact in run_rate["facts"] if fact["key"] == "run_rate") == 12.0

    last_over = client.post(endpoint, json={"question": "How many runs in the last over?"}).json()
    assert last_over["supported"] is True
    assert next(fact["value"] for fact in last_over["facts"] if fact["key"] == "over_runs") == 12


def test_unsupported_question_is_explicit_and_does_not_invent_facts(ask_match_context):
    client, _factory, match_id, _innings_id = ask_match_context
    response = client.post(
        f"/api/matches/{match_id}/ask/data", json={"question": "What is the weather?"}
    )
    assert response.status_code == 200
    assert response.json()["supported"] is False
    assert response.json()["intent"] is None
    assert response.json()["facts"] == []
    assert "top scorer" in response.json()["reason"].lower()


def test_empty_match_data_and_incomplete_over_are_reported(ask_match_context):
    client, _factory, match_id, _innings_id = ask_match_context
    endpoint = f"/api/matches/{match_id}/ask/data"
    top_scorer = client.post(endpoint, json={"question": "Who is the top scorer?"}).json()
    assert top_scorer["supported"] is True
    assert top_scorer["facts"] == []
    assert "no batter runs" in top_scorer["reason"].lower()

    last_over = client.post(endpoint, json={"question": "Runs in the last over?"}).json()
    assert last_over["supported"] is True
    assert last_over["facts"] == []
    assert "no completed over" in last_over["reason"].lower()


def test_question_validation_and_missing_match(ask_match_context):
    client, _factory, _match_id, _innings_id = ask_match_context
    missing = client.post(f"/api/matches/{uuid4()}/ask/data", json={"question": "score?"})
    blank = client.post(f"/api/matches/{_match_id}/ask/data", json={"question": "  "})
    oversized = client.post(
        f"/api/matches/{_match_id}/ask/data", json={"question": "x" * 301}
    )
    assert missing.status_code == 404
    assert blank.status_code == 422
    assert oversized.status_code == 422
