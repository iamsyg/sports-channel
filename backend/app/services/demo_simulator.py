import asyncio
import logging
import random
import time
from collections.abc import Callable
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.session import get_session_factory
from app.domain.scoring import Delivery, ExtraType, WicketType
from app.models import Innings, Match
from app.services.ball_service import persist_delivery
from app.services.match_service import DEMO_MATCH_ID

logger = logging.getLogger(__name__)


class DeliveryGenerator:
    """Seedable source of valid demo deliveries."""

    def __init__(self, seed: int | None = None) -> None:
        self._random = random.Random(seed)

    def player_names(self) -> tuple[str, str]:
        batter_name = self._random.choice(
            ["Aarav Mehta", "Rohan Shah", "Kabir Rao", "Ishaan Patel"]
        )
        bowler_name = self._random.choice(["Dev Singh", "Arjun Nair", "Vikram Das", "Neil Thomas"])
        return batter_name, bowler_name

    def next_delivery(self) -> Delivery:
        roll = self._random.random()
        if roll < 0.05:
            return Delivery(extra_runs=self._random.randint(1, 3), extra_type=ExtraType.WIDE)
        if roll < 0.10:
            return Delivery(
                batter_runs=self._random.choice([0, 1, 2, 4, 6]),
                extra_runs=1,
                extra_type=ExtraType.NO_BALL,
            )
        if roll < 0.12:
            wicket_type = self._random.choice([WicketType.BOWLED, WicketType.CAUGHT])
            return Delivery(is_wicket=True, wicket_type=wicket_type)

        return Delivery(batter_runs=self._random.choice([0, 0, 0, 1, 1, 2, 3, 4, 4, 6]))


def _active_innings(db: Session, match: Match) -> Innings:
    inning = db.scalar(
        select(Innings).where(
            Innings.match_id == match.id,
            Innings.cycle_number == match.current_cycle_number,
            Innings.innings_number == match.current_innings_number,
        )
    )
    if inning is not None and not inning.is_completed:
        return inning

    if inning is not None:
        if match.current_innings_number == 1:
            next_cycle = match.current_cycle_number
            next_innings = 2
            batting_team, bowling_team = match.team_b, match.team_a
        else:
            next_cycle = match.current_cycle_number + 1
            next_innings = 1
            batting_team, bowling_team = match.team_a, match.team_b
    else:
        next_cycle = match.current_cycle_number
        next_innings = match.current_innings_number or 1
        batting_team, bowling_team = (
            (match.team_a, match.team_b) if next_innings == 1 else (match.team_b, match.team_a)
        )

    next_inning = db.scalar(
        select(Innings).where(
            Innings.match_id == match.id,
            Innings.cycle_number == next_cycle,
            Innings.innings_number == next_innings,
        )
    )
    if next_inning is None:
        next_inning = Innings(
            match_id=match.id,
            cycle_number=next_cycle,
            innings_number=next_innings,
            batting_team=batting_team,
            bowling_team=bowling_team,
        )
        db.add(next_inning)
        db.flush()

    match.current_cycle_number = next_cycle
    match.current_innings_number = next_innings
    return next_inning


def simulate_one_delivery(
    session_factory: sessionmaker[Session],
    generator: DeliveryGenerator,
    match_id: UUID = DEMO_MATCH_ID,
) -> None:
    with session_factory() as db:
        match = db.scalar(select(Match).where(Match.id == match_id).with_for_update())
        if match is None:
            raise LookupError("Demo match was not found.")
        if match.status != "live":
            raise ValueError("Demo match is not live.")

        inning = _active_innings(db, match)
        innings_id = inning.id
        batter_name, bowler_name = generator.player_names()
        db.commit()

    with session_factory() as db:
        persist_delivery(
            db,
            match_id=match_id,
            innings_id=innings_id,
            delivery=generator.next_delivery(),
            batter_name=batter_name,
            bowler_name=bowler_name,
            commentary="Demo delivery",
        )


class DemoSimulator:
    """One cancellable delivery loop shared by app lifespans in this process."""

    def __init__(self, step: Callable[[], None], interval_seconds: float = 3.0) -> None:
        if interval_seconds <= 0:
            raise ValueError("Simulator interval must be positive.")
        self._step = step
        self._interval_seconds = interval_seconds
        self._owners: dict[int, object] = {}
        self._task: asyncio.Task[None] | None = None

    @property
    def running_task(self) -> asyncio.Task[None] | None:
        return self._task

    async def start(self, owner: object) -> asyncio.Task[None]:
        self._owners[id(owner)] = owner
        loop = asyncio.get_running_loop()
        if self._task is not None and not self._task.done():
            if self._task.get_loop() is not loop:
                raise RuntimeError("The demo simulator is already running on another event loop.")
            return self._task

        self._task = loop.create_task(self._run(), name="krikbuzz-demo-simulator")
        return self._task

    async def stop(self, owner: object) -> None:
        self._owners.pop(id(owner), None)
        if self._owners or self._task is None:
            return

        task = self._task
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        finally:
            if self._task is task:
                self._task = None

    async def _run(self) -> None:
        try:
            while True:
                started = time.monotonic()
                worker = asyncio.create_task(asyncio.to_thread(self._step))
                try:
                    await asyncio.shield(worker)
                except asyncio.CancelledError:
                    try:
                        await worker
                    except Exception:
                        pass
                    raise
                except Exception as error:
                    logger.warning(
                        "Demo simulator step failed",
                        extra={"error_type": type(error).__name__},
                    )
                elapsed = time.monotonic() - started
                await asyncio.sleep(max(0.0, self._interval_seconds - elapsed))
        except asyncio.CancelledError:
            raise


_generator = DeliveryGenerator()
demo_simulator = DemoSimulator(
    step=lambda: simulate_one_delivery(get_session_factory(), _generator)
)
