import asyncio
import logging
from collections.abc import Callable
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, joinedload, sessionmaker

from app.models import Ball, BallCommentary, Match
from app.schemas.ball import BallHistoryItem
from app.schemas.commentary import BallCommentaryResponse
from app.services.ball_commentary_service import BallCommentaryError, generate_ball_commentary
from app.services.live_connection_manager import live_connection_manager
from app.services.match_service import DEMO_MATCH_ID

logger = logging.getLogger(__name__)
PendingCommentary = tuple[UUID, int]


def _reset_generating_commentaries(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as db:
        db.execute(
            update(BallCommentary)
            .where(BallCommentary.status == "generating")
            .values(status="pending")
        )
        db.commit()


def _load_pending_commentaries(
    session_factory: sessionmaker[Session], limit: int = 1
) -> list[PendingCommentary]:
    with session_factory() as db:
        latest_demo_seq = db.scalar(
            select(func.max(Ball.seq)).where(Ball.match_id == DEMO_MATCH_ID)
        )
        if latest_demo_seq is not None:
            db.execute(
                update(BallCommentary)
                .where(
                    BallCommentary.match_id == DEMO_MATCH_ID,
                    BallCommentary.ball_seq < latest_demo_seq,
                    BallCommentary.status == "pending",
                )
                .values(status="failed", text=None, generated_at=None)
            )
            db.commit()
        rows = db.execute(
            select(BallCommentary.match_id, BallCommentary.ball_seq)
            .join(Match, Match.id == BallCommentary.match_id)
            .where(BallCommentary.status == "pending")
            .where(Match.is_paused.is_(False))
            .order_by(BallCommentary.created_at, BallCommentary.match_id, BallCommentary.ball_seq)
            .limit(limit)
        )
        return [(match_id, ball_seq) for match_id, ball_seq in rows]


def generate_commentary_once(
    session_factory: sessionmaker[Session],
    match_id: UUID,
    ball_seq: int,
    generator: Callable[[BallHistoryItem], str] = generate_ball_commentary,
) -> BallCommentaryResponse | None:
    """Claim one pending ball, generate once, persist completion/failure and return its state."""
    with session_factory() as db:
        claim = db.execute(
            update(BallCommentary)
            .where(
                BallCommentary.match_id == match_id,
                BallCommentary.ball_seq == ball_seq,
                BallCommentary.status == "pending",
                select(Match.id)
                .where(Match.id == match_id, Match.is_paused.is_(False))
                .exists(),
            )
            .values(status="generating")
        )
        db.commit()
        if not claim.rowcount:
            return None

        ball = db.scalar(
            select(Ball)
            .where(Ball.match_id == match_id, Ball.seq == ball_seq)
            .options(joinedload(Ball.innings), joinedload(Ball.ai_commentary))
        )
        if ball is None:
            logger.warning(
                "Commentary target ball is missing",
                extra={"match_id": str(match_id), "ball_seq": ball_seq},
            )
            return None
        ball_data = BallHistoryItem.from_ball(ball)

        match = db.get(Match, match_id)
        if match is None or match.is_paused:
            db.execute(
                update(BallCommentary)
                .where(
                    BallCommentary.match_id == match_id,
                    BallCommentary.ball_seq == ball_seq,
                    BallCommentary.status == "generating",
                )
                .values(status="pending")
            )
            db.commit()
            return None

    try:
        text = generator(ball_data)
    except Exception as error:
        error_status_code = error.status_code if isinstance(error, BallCommentaryError) else None
        error_message = str(error)[:300] or "Commentary generation failed"
        if error_status_code is not None and f"HTTP {error_status_code}" not in error_message:
            error_message = f"{error_message} (HTTP {error_status_code})"
        with session_factory() as db:
            db.execute(
                update(BallCommentary)
                .where(
                    BallCommentary.match_id == match_id,
                    BallCommentary.ball_seq == ball_seq,
                    BallCommentary.status == "generating",
                )
                .values(
                    status="failed",
                    text=None,
                    error_message=error_message,
                    error_status_code=error_status_code,
                    generated_at=None,
                )
            )
            db.commit()
        logger.warning(
            "AI commentary generation failed",
            extra={
                "match_id": str(match_id),
                "ball_seq": ball_seq,
                "error_type": type(error).__name__,
                "status_code": error_status_code,
            },
        )
    else:
        with session_factory() as db:
            row = db.scalar(
                select(BallCommentary).where(
                    BallCommentary.match_id == match_id,
                    BallCommentary.ball_seq == ball_seq,
                )
            )
            if row is None or row.status != "generating":
                return None
            row.status = "complete"
            row.text = text
            row.error_message = None
            row.error_status_code = None
            row.generated_at = func.now()
            db.commit()
            db.refresh(row)

    with session_factory() as db:
        row = db.scalar(
            select(BallCommentary).where(
                BallCommentary.match_id == match_id,
                BallCommentary.ball_seq == ball_seq,
            )
        )
        return BallCommentaryResponse.model_validate(row) if row is not None else None


class BallCommentaryWorker:
    """Single-process background worker for durable pending commentary rows."""

    def __init__(self, generator: Callable[[BallHistoryItem], str] = generate_ball_commentary):
        self._generator = generator
        self._loop: asyncio.AbstractEventLoop | None = None
        self._session_factory: sessionmaker[Session] | None = None
        self._wake: asyncio.Event | None = None
        self._task: asyncio.Task[None] | None = None
        self._owners: dict[int, object] = {}

    async def start(self, owner: object, session_factory: sessionmaker[Session]) -> None:
        loop = asyncio.get_running_loop()
        self._owners[id(owner)] = owner
        if self._task is not None and not self._task.done():
            if self._loop is not loop:
                raise RuntimeError(
                    "The commentary worker is already running on another event loop."
                )
            return

        self._loop = loop
        self._session_factory = session_factory
        self._wake = asyncio.Event()
        await asyncio.to_thread(_reset_generating_commentaries, session_factory)
        self._wake.set()
        self._task = loop.create_task(self._run(), name="krikbuzz-ball-commentary-worker")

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
                self._loop = None
                self._session_factory = None
                self._wake = None

    def notify(self) -> None:
        loop, wake = self._loop, self._wake
        if loop is None or loop.is_closed() or wake is None:
            return
        try:
            loop.call_soon_threadsafe(wake.set)
        except RuntimeError:
            logger.debug("Commentary wake skipped because the worker loop has stopped")

    async def _run(self) -> None:
        assert self._session_factory is not None
        assert self._wake is not None
        session_factory = self._session_factory
        wake = self._wake
        while True:
            wake.clear()
            pending = await asyncio.to_thread(_load_pending_commentaries, session_factory)
            if pending:
                match_id, ball_seq = pending[0]
                try:
                    outcome = await asyncio.to_thread(
                        generate_commentary_once,
                        session_factory,
                        match_id,
                        ball_seq,
                        self._generator,
                    )
                    if outcome is not None:
                        live_connection_manager.publish_commentary(outcome)
                except Exception as error:
                    logger.warning(
                        "Commentary worker item failed",
                        extra={"error_type": type(error).__name__},
                    )
                continue

            try:
                await asyncio.wait_for(wake.wait(), timeout=1.0)
            except TimeoutError:
                continue


ball_commentary_worker = BallCommentaryWorker()
