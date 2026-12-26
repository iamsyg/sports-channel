import asyncio
from time import perf_counter, sleep
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from starlette.websockets import WebSocketDisconnect

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_db, get_session_factory
from app.domain.scoring import Delivery, ExtraType
from app.main import create_app
from app.models import Ball, Innings, Match
from app.services.ball_service import persist_delivery
from app.services.live_connection_manager import LiveConnectionManager, live_connection_manager


@pytest.fixture
def ball_client(monkeypatch: pytest.MonkeyPatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")
    get_settings.cache_clear()
    database_path = (tmp_path / "balls.db").as_posix()
    engine = create_engine(f"sqlite:///{database_path}", connect_args={"check_same_thread": False})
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
    app.dependency_overrides[get_session_factory] = lambda: factory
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


def test_live_websocket_broadcasts_committed_ball_to_each_match_client(ball_client):
    client, factory, (match_id, innings_id) = ball_client
    url = f"/ws?matchId={match_id}&since=0"

    with client.websocket_connect(url) as first, client.websocket_connect(url) as second:
        sleep(0.05)
        started = perf_counter()
        written = _write(factory, match_id, innings_id, Delivery(batter_runs=4))
        with factory() as db:
            assert db.get(Ball, written.id) is not None

        first_event = first.receive_json()
        second_event = second.receive_json()
        next_written = _write(factory, match_id, innings_id, Delivery(batter_runs=1))
        next_first_event = first.receive_json()
        next_second_event = second.receive_json()
        latency_seconds = perf_counter() - started

    assert first_event == second_event
    assert next_first_event == next_second_event
    assert first_event["type"] == "ball"
    assert first_event["seq"] == 1
    assert first_event["ball"]["seq"] == 1
    assert first_event["ball"]["match_id"] == str(match_id)
    assert first_event["ball"]["runs_off_bat"] == 4
    assert next_written.seq == 2
    assert [first_event["seq"], next_first_event["seq"]] == [1, 2]
    assert latency_seconds < 1.0


def test_websocket_ball_contract_matches_rest_history_and_scoreboard(ball_client):
    client, factory, (match_id, innings_id) = ball_client
    written = _write(
        factory,
        match_id,
        innings_id,
        Delivery(batter_runs=4, extra_runs=1, extra_type=ExtraType.NO_BALL),
    )
    history = client.get(f"/api/matches/{match_id}/balls?since=0").json()
    scoreboard = client.get(f"/api/matches/{match_id}/scoreboard").json()

    with client.websocket_connect(f"/ws?matchId={match_id}&since=0") as websocket:
        event = websocket.receive_json()

    assert event["type"] == "ball"
    assert event["seq"] == written.seq
    assert event["ball"] == history["balls"][0]
    assert scoreboard["innings"][0]["runs"] == 5
    assert scoreboard["innings"][0]["legal_balls"] == 0


def test_websocket_responds_to_heartbeat_ping(ball_client):
    client, _, (match_id, _) = ball_client
    with client.websocket_connect(f"/ws?matchId={match_id}&since=0") as websocket:
        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}


def test_live_websocket_rejects_unknown_match(ball_client):
    client, _, _ = ball_client
    with pytest.raises(WebSocketDisconnect) as error:
        with client.websocket_connect(f"/ws?matchId={uuid4()}&since=0"):
            pass
    assert error.value.code == 1008


def test_websocket_reconnect_replays_missed_balls_and_repeats(ball_client):
    client, factory, (match_id, innings_id) = ball_client
    first = _write(factory, match_id, innings_id, Delivery(batter_runs=1))

    with client.websocket_connect(f"/ws?matchId={match_id}&since=0") as first_connection:
        assert first_connection.receive_json()["seq"] == first.seq

    second = _write(factory, match_id, innings_id, Delivery(batter_runs=2))
    third = _write(factory, match_id, innings_id, Delivery(batter_runs=3))
    with client.websocket_connect(f"/ws?matchId={match_id}&since={first.seq}") as second_connection:
        replay = [second_connection.receive_json(), second_connection.receive_json()]
    assert [event["seq"] for event in replay] == [second.seq, third.seq]

    fourth = _write(factory, match_id, innings_id, Delivery(batter_runs=4))
    with client.websocket_connect(f"/ws?matchId={match_id}&since={third.seq}") as third_connection:
        assert third_connection.receive_json()["seq"] == fourth.seq


def test_websocket_rejects_future_replay_cursor(ball_client):
    client, factory, (match_id, innings_id) = ball_client
    _write(factory, match_id, innings_id, Delivery())

    with client.websocket_connect(f"/ws?matchId={match_id}&since=2") as websocket:
        with pytest.raises(WebSocketDisconnect) as error:
            websocket.receive_json()
        assert error.value.code == 1008


def test_websocket_rejects_negative_replay_cursor(ball_client):
    client, _, (match_id, _) = ball_client
    with pytest.raises(WebSocketDisconnect) as error:
        with client.websocket_connect(f"/ws?matchId={match_id}&since=-1"):
            pass
    assert error.value.code == 1008


def test_live_event_during_replay_is_sent_after_replay_in_order():
    manager = LiveConnectionManager()
    match_id = uuid4()

    class RecordingWebSocket:
        def __init__(self):
            self.events = []

        async def accept(self):
            pass

        async def send_json(self, event):
            self.events.append(event)

    websocket = RecordingWebSocket()

    async def exercise_handoff():
        await manager.begin_replay(match_id, websocket, since=0)
        manager.publish_committed(match_id, {"type": "ball", "seq": 2, "ball": {"seq": 2}})
        manager.publish_committed(match_id, {"type": "ball", "seq": 3, "ball": {"seq": 3}})
        await asyncio.sleep(0.01)
        assert websocket.events == []

        completed = await manager.finish_replay(
            match_id,
            websocket,
            [
                {"type": "ball", "seq": 1, "ball": {"seq": 1}},
                {"type": "ball", "seq": 2, "ball": {"seq": 2}},
            ],
        )
        assert completed is True
        assert [event["seq"] for event in websocket.events] == [1, 2, 3]
        await manager.disconnect(match_id, websocket)

    asyncio.run(exercise_handoff())


def test_live_publish_failure_does_not_undo_committed_ball(ball_client, monkeypatch):
    _, factory, (match_id, innings_id) = ball_client

    def fail_publish(_ball):
        raise RuntimeError("WebSocket loop is unavailable")

    monkeypatch.setattr(live_connection_manager, "publish_ball", fail_publish)
    written = _write(factory, match_id, innings_id, Delivery(batter_runs=2))

    with factory() as db:
        assert db.get(Ball, written.id) is not None


def test_replay_buffer_evicts_slow_client(monkeypatch):
    import app.services.live_connection_manager as manager_module

    match_id = uuid4()
    manager = LiveConnectionManager()
    monkeypatch.setattr(manager_module, "MAX_BUFFERED_BALL_EVENTS", 2)

    class SlowWebSocket:
        close_code = None

        async def accept(self):
            return None

        async def close(self, code, reason):
            self.close_code = code

    websocket = SlowWebSocket()

    async def exercise():
        await manager.begin_replay(match_id, websocket, since=0)
        await manager._broadcast(match_id, {"type": "ball", "seq": 1})
        await manager._broadcast(match_id, {"type": "ball", "seq": 2})
        await manager._broadcast(match_id, {"type": "ball", "seq": 3})
        await asyncio.sleep(0)
        assert manager.connection_count == 0
        assert websocket.close_code == 1013

    asyncio.run(exercise())


def test_websocket_send_timeout_removes_unresponsive_client(monkeypatch):
    import app.services.live_connection_manager as manager_module

    match_id = uuid4()
    manager = LiveConnectionManager()
    monkeypatch.setattr(manager_module, "WEBSOCKET_SEND_TIMEOUT_SECONDS", 0.01)

    class HungWebSocket:
        async def accept(self):
            return None

        async def send_json(self, _event):
            await asyncio.sleep(1)

    websocket = HungWebSocket()

    async def exercise():
        await manager.begin_replay(match_id, websocket, since=0)
        completed = await manager.finish_replay(match_id, websocket, [{"type": "ball", "seq": 1}])
        assert completed is False
        assert manager.connection_count == 0

    asyncio.run(exercise())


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


def test_scoreboard_reconstructs_totals_and_innings_on_refresh(ball_client):
    client, factory, (match_id, first_innings_id) = ball_client
    _write(factory, match_id, first_innings_id, Delivery(batter_runs=4))
    _write(
        factory,
        match_id,
        first_innings_id,
        Delivery(extra_runs=2, extra_type=ExtraType.WIDE),
    )
    with factory() as db:
        match = db.get(Match, match_id)
        second = Innings(innings_number=2, batting_team="South", bowling_team="North")
        match.innings.append(second)
        match.current_innings_number = 2
        db.commit()
        second_id = second.id
    _write(
        factory,
        match_id,
        second_id,
        Delivery(batter_runs=4, extra_runs=1, extra_type=ExtraType.NO_BALL),
    )

    first_response = client.get(f"/api/matches/{match_id}/scoreboard")
    refreshed_response = client.get(f"/api/matches/{match_id}/scoreboard")
    assert first_response.status_code == 200
    assert first_response.json() == refreshed_response.json()
    payload = first_response.json()
    assert payload["current_innings_number"] == 2
    assert [innings["runs"] for innings in payload["innings"]] == [6, 5]
    assert [innings["overs"] for innings in payload["innings"]] == ["0.1", "0.0"]
    assert [innings["run_rate"] for innings in payload["innings"]] == [36.0, 0.0]
    assert payload["innings"][0]["batter_runs"] == 4
    assert payload["innings"][0]["extras"] == 2
    assert payload["innings"][1]["recorded_deliveries"] == 1


def test_scoreboard_zero_balls_and_unknown_match(ball_client):
    client, _, (match_id, _) = ball_client
    response = client.get(f"/api/matches/{match_id}/scoreboard")
    assert response.status_code == 200
    assert response.json()["innings"][0]["overs"] == "0.0"
    assert response.json()["innings"][0]["run_rate"] == 0.0
    assert client.get(f"/api/matches/{uuid4()}/scoreboard").status_code == 404
