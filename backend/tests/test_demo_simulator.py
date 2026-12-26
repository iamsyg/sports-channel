import asyncio
import time
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from alembic import command
from alembic.config import Config
from app.core.config import get_settings
from app.db.base import Base
from app.domain.scoring import Delivery
from app.models import Ball, Innings, Match
from app.services.ball_service import persist_delivery
from app.services.demo_simulator import (
    DeliveryGenerator,
    DemoSimulator,
    simulate_one_delivery,
)
from app.services.match_service import DEMO_MATCH_ID


@pytest.fixture
def simulator_database():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as db:
        match = Match(
            id=DEMO_MATCH_ID,
            title="Demo T20",
            team_a="Krikbuzz Warriors",
            team_b="Krikbuzz Strikers",
            status="live",
            overs_per_innings=1,
            current_innings_number=1,
            current_cycle_number=1,
        )
        match.innings.append(
            Innings(
                cycle_number=1,
                innings_number=1,
                batting_team=match.team_a,
                bowling_team=match.team_b,
            )
        )
        db.add(match)
        db.commit()
    yield factory
    engine.dispose()


def test_delivery_generator_is_repeatable_with_seed() -> None:
    first = DeliveryGenerator(seed=90210)
    second = DeliveryGenerator(seed=90210)
    first_sequence = [(first.player_names(), first.next_delivery()) for _ in range(30)]
    second_sequence = [(second.player_names(), second.next_delivery()) for _ in range(30)]
    assert first_sequence == second_sequence


def _complete_current_innings(factory: sessionmaker[Session], match_id) -> None:
    while True:
        with factory() as db:
            match = db.get(Match, match_id)
            inning = db.scalar(
                select(Innings).where(
                    Innings.match_id == match_id,
                    Innings.cycle_number == match.current_cycle_number,
                    Innings.innings_number == match.current_innings_number,
                )
            )
            if inning.is_completed:
                return
            inning_id = inning.id
        with factory() as db:
            persist_delivery(
                db,
                match_id=match_id,
                innings_id=inning_id,
                delivery=Delivery(batter_runs=1),
                batter_name="Batter A",
                bowler_name="Bowler B",
            )


def test_simulator_rolls_innings_and_starts_new_cycles(simulator_database) -> None:
    factory = simulator_database
    generator = DeliveryGenerator(seed=7)
    simulate_one_delivery(factory, generator)

    _complete_current_innings(factory, DEMO_MATCH_ID)
    simulate_one_delivery(factory, generator)
    with factory() as db:
        match = db.get(Match, DEMO_MATCH_ID)
        second = db.scalar(
            select(Innings).where(
                Innings.match_id == DEMO_MATCH_ID,
                Innings.cycle_number == 1,
                Innings.innings_number == 2,
            )
        )
        assert match.current_cycle_number == 1
        assert match.current_innings_number == 2
        assert second.batting_team == "Krikbuzz Strikers"

    _complete_current_innings(factory, DEMO_MATCH_ID)
    with factory() as db:
        last_before_new_cycle = db.scalar(
            select(Ball.seq)
            .where(Ball.match_id == DEMO_MATCH_ID)
            .order_by(Ball.seq.desc())
            .limit(1)
        )
    simulate_one_delivery(factory, generator)

    with factory() as db:
        match = db.get(Match, DEMO_MATCH_ID)
        active = db.scalar(
            select(Innings).where(
                Innings.match_id == DEMO_MATCH_ID,
                Innings.cycle_number == 2,
                Innings.innings_number == 1,
            )
        )
        all_balls = list(
            db.scalars(select(Ball).where(Ball.match_id == DEMO_MATCH_ID).order_by(Ball.seq))
        )
        assert match.current_cycle_number == 2
        assert match.current_innings_number == 1
        assert active.batting_team == "Krikbuzz Warriors"
        assert len({ball.seq for ball in all_balls}) == len(all_balls)
        assert all_balls[-1].seq > last_before_new_cycle


def test_lifecycle_starts_one_loop_and_stops_it_cleanly() -> None:
    async def run() -> None:
        ticks: list[float] = []
        simulator = DemoSimulator(lambda: ticks.append(time.monotonic()), interval_seconds=0.02)
        first_app = object()
        second_app = object()

        first_task = await simulator.start(first_app)
        second_task = await simulator.start(first_app)
        shared_task = await simulator.start(second_app)
        assert first_task is second_task is shared_task

        await asyncio.sleep(0.06)
        await simulator.stop(first_app)
        assert not shared_task.done()
        await simulator.stop(second_app)
        assert shared_task.cancelled()
        assert simulator.running_task is None
        assert len(ticks) >= 2

    asyncio.run(run())


def test_cycle_migration_supports_multiple_rounds(tmp_path: Path, monkeypatch) -> None:
    db_url = f"sqlite:///{(tmp_path / 'cycles.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")
    get_settings.cache_clear()

    backend_dir = Path(__file__).resolve().parent.parent
    config = Config(str(backend_dir / "alembic.ini"))
    config.set_main_option("script_location", str(backend_dir / "alembic"))
    command.upgrade(config, "head")

    engine = create_engine(db_url)
    with Session(engine) as db:
        match = Match(
            title="Cycle test",
            team_a="North",
            team_b="South",
            status="live",
            current_innings_number=1,
            current_cycle_number=2,
        )
        db.add(match)
        db.flush()
        db.add_all(
            [
                Innings(
                    match_id=match.id,
                    cycle_number=1,
                    innings_number=1,
                    batting_team="North",
                    bowling_team="South",
                ),
                Innings(
                    match_id=match.id,
                    cycle_number=2,
                    innings_number=1,
                    batting_team="North",
                    bowling_team="South",
                ),
            ]
        )
        db.commit()

    assert "current_cycle_number" in {
        column["name"] for column in inspect(engine).get_columns("matches")
    }
    assert "cycle_number" in {column["name"] for column in inspect(engine).get_columns("innings")}
    engine.dispose()
    with pytest.raises(RuntimeError, match="Cannot downgrade demo cycles"):
        command.downgrade(config, "base")
    get_settings.cache_clear()


def test_running_loop_persists_deliveries_on_cadence(simulator_database) -> None:
    async def run() -> int:
        factory = simulator_database
        generator = DeliveryGenerator(seed=77)
        owner = object()
        simulator = DemoSimulator(
            lambda: simulate_one_delivery(factory, generator),
            interval_seconds=0.02,
        )
        await simulator.start(owner)
        await asyncio.sleep(0.07)
        await simulator.stop(owner)
        with factory() as db:
            return db.scalar(
                select(func.count()).select_from(Ball).where(Ball.match_id == DEMO_MATCH_ID)
            )

    persisted_count = asyncio.run(run())
    assert persisted_count >= 2


def test_paused_match_does_not_persist_a_delivery(simulator_database) -> None:
    factory = simulator_database
    with factory() as db:
        match = db.get(Match, DEMO_MATCH_ID)
        match.is_paused = True
        db.commit()

    assert simulate_one_delivery(factory, DeliveryGenerator(seed=8)) is None
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(Ball)) == 0


def test_simulator_waits_for_commentary_then_applies_five_second_delay() -> None:
    async def run() -> list[float]:
        delivered: list[float] = []
        waits: list[tuple[object, int]] = []
        event = asyncio.Event()

        async def wait_for_commentary(match_id, ball_seq) -> bool:
            waits.append((match_id, ball_seq))
            await event.wait()
            return True

        def step():
            delivered.append(time.monotonic())
            return DEMO_MATCH_ID, len(delivered)

        simulator = DemoSimulator(
            step,
            interval_seconds=0.01,
            wait_for_commentary=wait_for_commentary,
            post_commentary_delay_seconds=0.05,
        )
        owner = object()
        await simulator.start(owner)
        await asyncio.sleep(0.03)
        assert len(waits) == 1
        event.set()
        await asyncio.sleep(0.08)
        await simulator.stop(owner)
        assert len(delivered) == 2
        assert delivered[1] - delivered[0] >= 0.05
        assert waits == [(DEMO_MATCH_ID, 1), (DEMO_MATCH_ID, 2)]
        return delivered

    asyncio.run(run())
