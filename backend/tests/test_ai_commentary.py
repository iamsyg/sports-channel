import asyncio
from threading import Event
from uuid import UUID

from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.domain.scoring import Delivery
from app.models import Ball, BallCommentary, Innings, Match
from app.schemas.ball import BallHistoryItem
from app.services.ball_commentary_worker import (
    BallCommentaryWorker,
    _load_pending_commentaries,
    generate_commentary_once,
)
from app.services.ball_service import persist_delivery
from app.services.live_connection_manager import live_connection_manager
from app.services.match_service import DEMO_MATCH_ID


def commentary_context():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as db:
        match = Match(
            title="Commentary T20",
            team_a="North",
            team_b="South",
            status="live",
            overs_per_innings=2,
            current_innings_number=1,
        )
        innings = Innings(
            innings_number=1,
            batting_team="North",
            bowling_team="South",
        )
        match.innings.append(innings)
        db.add(match)
        db.commit()
        match_id, innings_id = match.id, innings.id
    return engine, factory, match_id, innings_id


def add_ball(factory, match_id: UUID, innings_id: UUID):
    with factory() as db:
        return persist_delivery(
            db,
            match_id=match_id,
            innings_id=innings_id,
            delivery=Delivery(batter_runs=4),
            batter_name="Batter A",
            bowler_name="Bowler B",
        )


def test_commentary_is_stored_and_duplicate_generation_is_idempotent():
    engine, factory, match_id, innings_id = commentary_context()
    try:
        ball = add_ball(factory, match_id, innings_id)
        calls: list[BallHistoryItem] = []

        def generate(ball_data: BallHistoryItem) -> str:
            calls.append(ball_data)
            return "A crisp drive races to the boundary."

        first = generate_commentary_once(factory, match_id, ball.seq, generate)
        second = generate_commentary_once(factory, match_id, ball.seq, generate)

        assert first is not None
        assert first.status == "complete"
        assert first.text == "A crisp drive races to the boundary."
        assert first.ball_seq == ball.seq
        assert second is None
        assert len(calls) == 1
        with factory() as db:
            rows = db.scalars(select(BallCommentary)).all()
            assert len(rows) == 1
            assert rows[0].status == "complete"
    finally:
        engine.dispose()


def test_commentary_failure_marks_ball_without_blocking_or_duplicate_retry():
    engine, factory, match_id, innings_id = commentary_context()
    try:
        ball = add_ball(factory, match_id, innings_id)
        calls = 0

        def fail(_ball_data: BallHistoryItem) -> str:
            nonlocal calls
            calls += 1
            raise TimeoutError("provider timeout")

        result = generate_commentary_once(factory, match_id, ball.seq, fail)
        duplicate = generate_commentary_once(factory, match_id, ball.seq, fail)
        assert result is not None
        assert result.status == "failed"
        assert result.text is None
        assert duplicate is None
        assert calls == 1
    finally:
        engine.dispose()


def test_ball_websocket_event_precedes_slow_commentary_completion():
    engine, factory, match_id, innings_id = commentary_context()
    generation_started = Event()
    finish_generation = Event()

    def slow_generate(_ball_data: BallHistoryItem) -> str:
        generation_started.set()
        if not finish_generation.wait(timeout=3):
            raise TimeoutError("mock commentary provider timeout")
        return "The batter finds the rope with a clean strike."

    worker = BallCommentaryWorker(generator=slow_generate)
    owner = object()

    class RecordingWebSocket:
        def __init__(self):
            self.events = []

        async def accept(self):
            pass

        async def send_json(self, event):
            self.events.append(event)

    websocket = RecordingWebSocket()

    async def wait_for_event(predicate):
        for _ in range(200):
            for item in websocket.events:
                if predicate(item):
                    return item
            await asyncio.sleep(0.01)
        raise AssertionError("Expected live event was not delivered")

    async def exercise():
        await live_connection_manager.begin_replay(match_id, websocket, since=0)
        await live_connection_manager.finish_replay(match_id, websocket, [])
        await worker.start(owner, factory)
        try:
            ball = add_ball(factory, match_id, innings_id)
            ball_event = await wait_for_event(lambda item: item.get("type") == "ball")
            assert await asyncio.to_thread(generation_started.wait, 2)
            assert ball_event["seq"] == ball.seq
            assert ball_event["ball"]["ai_commentary_status"] == "pending"
            assert not any(event.get("type") == "commentary" for event in websocket.events)

            finish_generation.set()
            commentary_event = await wait_for_event(lambda item: item.get("type") == "commentary")
            assert commentary_event["seq"] == ball.seq
            assert commentary_event["status"] == "complete"
            assert commentary_event["text"] == "The batter finds the rope with a clean strike."
        finally:
            finish_generation.set()
            await worker.stop(owner)
            await live_connection_manager.disconnect(match_id, websocket)

    try:
        asyncio.run(exercise())
    finally:
        engine.dispose()


def test_ball_history_exposes_commentary_state_for_page_reload():
    engine, factory, match_id, innings_id = commentary_context()
    try:
        ball = add_ball(factory, match_id, innings_id)
        with factory() as db:
            stored = db.scalar(
                select(Ball).where(Ball.match_id == match_id, Ball.seq == ball.seq)
            )
            item = BallHistoryItem.from_ball(stored)
        assert item.ai_commentary is None
        assert item.ai_commentary_status == "pending"
    finally:
        engine.dispose()


def test_demo_worker_skips_stale_backlog_and_keeps_only_latest_ball_pending():
    engine, factory, _match_id, _innings_id = commentary_context()
    try:
        with factory() as db:
            match = Match(
                id=DEMO_MATCH_ID,
                title="Demo",
                team_a="North",
                team_b="South",
                status="live",
                overs_per_innings=20,
                current_innings_number=1,
            )
            innings = Innings(
                match_id=DEMO_MATCH_ID,
                innings_number=1,
                batting_team="North",
                bowling_team="South",
            )
            db.add_all([match, innings])
            db.commit()
            innings_id = innings.id

        for _ in range(3):
            add_ball(factory, DEMO_MATCH_ID, innings_id)

        assert _load_pending_commentaries(factory) == [(DEMO_MATCH_ID, 3)]
        with factory() as db:
            rows = list(
                db.scalars(
                    select(BallCommentary)
                    .where(BallCommentary.match_id == DEMO_MATCH_ID)
                    .order_by(BallCommentary.ball_seq)
                )
            )
            assert [row.status for row in rows] == ["failed", "failed", "pending"]
    finally:
        engine.dispose()
