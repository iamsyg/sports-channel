import logging
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.domain.scoring import (
    Delivery,
    ScoreState,
    apply_delivery,
    is_innings_complete,
    is_legal_delivery,
)
from app.models import Ball, BallCommentary, Innings, Match
from app.schemas.ball import BallHistoryItem
from app.services.ball_commentary_worker import ball_commentary_worker
from app.services.live_connection_manager import live_connection_manager
from app.services.prediction_scoring_service import score_completed_over

logger = logging.getLogger(__name__)


def get_ball_history(db: Session, match_id: UUID, since: int = 0) -> list[Ball]:
    statement = (
        select(Ball)
        .options(joinedload(Ball.innings), joinedload(Ball.ai_commentary))
        .where(Ball.match_id == match_id, Ball.seq > since)
        .order_by(Ball.seq.asc())
    )
    return list(db.scalars(statement))


def persist_delivery(
    db: Session,
    *,
    match_id: UUID,
    innings_id: UUID,
    delivery: Delivery,
    batter_name: str,
    bowler_name: str,
    commentary: str | None = None,
) -> Ball:
    """Persist a delivery and its innings totals in one transaction."""
    if not batter_name.strip() or len(batter_name) > 100:
        raise ValueError("Batter name must contain 1 to 100 characters.")
    if not bowler_name.strip() or len(bowler_name) > 100:
        raise ValueError("Bowler name must contain 1 to 100 characters.")

    try:
        match = db.scalar(select(Match).where(Match.id == match_id).with_for_update())
        if match is None:
            raise LookupError("Match not found.")
        if match.status != "live":
            raise ValueError("Cannot record a delivery for a match that is not live.")
        if match.is_paused:
            raise ValueError("Cannot record a delivery while the match is paused.")

        innings = db.scalar(
            select(Innings)
            .where(
                Innings.id == innings_id,
                Innings.match_id == match_id,
                Innings.cycle_number == match.current_cycle_number,
            )
            .with_for_update()
        )
        if innings is None:
            raise LookupError("Innings not found for this match.")
        if (
            match.current_innings_number is not None
            and innings.innings_number != match.current_innings_number
        ):
            raise ValueError("Cannot record a delivery for an inactive innings.")

        batter_runs, extras, recorded = db.execute(
            select(
                func.coalesce(func.sum(Ball.runs_off_bat), 0),
                func.coalesce(func.sum(Ball.extra_runs), 0),
                func.count(Ball.id),
            ).where(Ball.innings_id == innings_id)
        ).one()
        state = ScoreState(
            total_runs=innings.runs,
            batter_runs=batter_runs,
            extras=extras,
            wickets=innings.wickets,
            legal_balls=innings.legal_balls,
            recorded_deliveries=recorded,
        )
        updated = apply_delivery(
            state,
            delivery,
            overs_per_innings=match.overs_per_innings,
        )

        next_seq = (
            db.scalar(select(func.coalesce(func.max(Ball.seq), 0)).where(Ball.match_id == match_id))
            or 0
        )
        next_seq += 1
        ball = Ball(
            id=uuid4(),
            match_id=match_id,
            innings_id=innings_id,
            seq=next_seq,
            over_number=state.legal_balls // 6,
            ball_in_over=state.legal_balls % 6 + 1,
            runs_off_bat=delivery.batter_runs,
            extra_runs=delivery.extra_runs,
            extra_type=delivery.extra_type.value if delivery.extra_type else None,
            is_legal=is_legal_delivery(delivery),
            is_wicket=delivery.is_wicket,
            wicket_type=delivery.wicket_type.value if delivery.wicket_type else None,
            batter_name=batter_name.strip(),
            bowler_name=bowler_name.strip(),
            commentary=commentary,
        )
        innings.runs = updated.total_runs
        innings.wickets = updated.wickets
        innings.legal_balls = updated.legal_balls
        innings.is_completed = is_innings_complete(updated, match.overs_per_innings)
        db.add(ball)
        db.flush()
        ball.ai_commentary = BallCommentary(
            match_id=match_id,
            ball_seq=ball.seq,
            status="pending",
        )
        if updated.legal_balls > state.legal_balls and updated.legal_balls % 6 == 0:
            score_completed_over(
                db,
                match_id=match_id,
                cycle_number=innings.cycle_number,
                innings_number=innings.innings_number,
                over=updated.legal_balls // 6,
            )
        db.commit()
        try:
            live_connection_manager.publish_ball(BallHistoryItem.from_ball(ball))
        except Exception:
            logger.exception("Committed ball could not be queued for live delivery")
        try:
            ball_commentary_worker.notify()
        except Exception:
            logger.exception("Committed ball commentary could not be queued")
        return ball
    except Exception:
        db.rollback()
        raise
