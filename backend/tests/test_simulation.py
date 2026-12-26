from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.api.simulation as simulation_api
from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import get_db
from app.domain.scoring import Delivery
from app.main import create_app
from app.models import BallCommentary, Match, User
from app.services.ball_service import persist_delivery
from app.services.match_service import DEMO_MATCH_ID, seed_demo_match


@pytest.fixture
def simulation_context(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as db:
        seed_demo_match(db)
        match = db.get(Match, DEMO_MATCH_ID)
        match.is_paused = True
        fan = User(
            email="sim-fan@example.test",
            display_name="Fan",
            password_hash="unused",
            role="fan",
        )
        admin = User(
            email="sim-admin@example.test",
            display_name="Admin",
            password_hash="unused",
            role="admin",
        )
        db.add_all([fan, admin])
        db.commit()
        fan_token = create_access_token(str(fan.id), "fan")
        admin_token = create_access_token(str(admin.id), "admin")

    def override_db():
        with factory() as db:
            yield db

    app = create_app()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    yield client, factory, fan_token, admin_token
    client.close()
    engine.dispose()


def test_simulate_endpoint_requires_admin_and_does_not_touch_fan_request(
    simulation_context, monkeypatch
):
    client, factory, fan_token, _admin_token = simulation_context
    starts = []

    async def start(owner):
        starts.append(owner)

    monkeypatch.setattr(simulation_api.demo_simulator, "start", start)
    response = client.post(
        f"/api/matches/{DEMO_MATCH_ID}/simulate",
        headers={"Authorization": f"Bearer {fan_token}"},
    )
    assert response.status_code == 403
    assert starts == []
    with factory() as db:
        assert db.get(Match, DEMO_MATCH_ID).is_paused is True


def test_admin_simulate_resumes_demo_and_repeated_calls_keep_one_loop(
    simulation_context, monkeypatch
):
    client, factory, _fan_token, admin_token = simulation_context
    with factory() as db:
        match = db.get(Match, DEMO_MATCH_ID)
        match.is_paused = False
        db.commit()
        ball = persist_delivery(
            db,
            match_id=DEMO_MATCH_ID,
            innings_id=match.innings[0].id,
            delivery=Delivery(batter_runs=1),
            batter_name="Batter",
            bowler_name="Bowler",
        )
        commentary = db.get(BallCommentary, ball.ai_commentary.id)
        commentary.status = "failed"
        match.is_paused = True
        db.commit()

    class IdempotentSimulator:
        def __init__(self):
            self.start_calls = 0
            self.tasks_created = 0
            self.task = None

        async def start(self, _owner):
            self.start_calls += 1
            if self.task is None:
                self.task = object()
                self.tasks_created += 1
            return self.task

    simulator = IdempotentSimulator()
    monkeypatch.setattr(simulation_api, "demo_simulator", simulator)
    path = f"/api/matches/{DEMO_MATCH_ID}/simulate"
    headers = {"Authorization": f"Bearer {admin_token}"}
    first = client.post(path, headers=headers)
    second = client.post(path, headers=headers)

    assert first.status_code == second.status_code == 200
    assert first.json() == {
        "match_id": str(DEMO_MATCH_ID),
        "simulator_running": True,
        "match_paused": False,
    }
    assert second.json() == first.json()
    assert simulator.start_calls == 2
    assert simulator.tasks_created == 1
    with factory() as db:
        assert db.get(Match, DEMO_MATCH_ID).is_paused is False
        commentary = db.scalar(
            select(BallCommentary).where(
                BallCommentary.match_id == DEMO_MATCH_ID,
                BallCommentary.ball_seq == 1,
            )
        )
        assert commentary.status == "pending"
        commentary.status = "failed"
        db.commit()

    client.post(path, headers=headers)
    with factory() as db:
        commentary = db.scalar(
            select(BallCommentary).where(
                BallCommentary.match_id == DEMO_MATCH_ID,
                BallCommentary.ball_seq == 1,
            )
        )
        assert commentary.status == "failed"


def test_simulate_endpoint_is_limited_to_demo_match(simulation_context):
    client, _factory, _fan_token, admin_token = simulation_context
    response = client.post(
        f"/api/matches/{uuid4()}/simulate",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 422
