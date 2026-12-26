from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.ball import Ball
from app.models.innings import Innings
from app.models.match import Match
from app.models.prediction import Prediction
from app.schemas.prediction import PredictionCreate, PredictionWindowResponse


def get_prediction_window(
    db: Session,
    match_id: UUID,
    *,
    lock_match: bool = False,
) -> PredictionWindowResponse:
    statement = select(Match).where(Match.id == match_id)
    if lock_match:
        statement = statement.with_for_update()
    match = db.scalar(statement)
    if match is None:
        raise LookupError("Match not found.")

    cycle_number = match.current_cycle_number
    innings_number = match.current_innings_number

    def closed(reason: str, over: int | None = None) -> PredictionWindowResponse:
        return PredictionWindowResponse(
            cycle_number=cycle_number,
            innings=innings_number,
            over=over,
            is_open=False,
            reason=reason,
        )

    if match.status != "live":
        return closed("Predictions are closed because the match is not live.")
    if innings_number is None:
        return closed("Predictions are closed until an innings is active.")

    innings = db.scalar(
        select(Innings).where(
            Innings.match_id == match_id,
            Innings.cycle_number == cycle_number,
            Innings.innings_number == innings_number,
        )
    )
    if innings is None or innings.is_completed:
        return closed("Predictions are closed because the innings is complete.")

    most_recent_started_over = db.scalar(
        select(func.max(Ball.over_number)).where(Ball.innings_id == innings.id)
    )
    next_over = (most_recent_started_over + 2) if most_recent_started_over is not None else 1
    if next_over > match.overs_per_innings:
        return closed("There is no upcoming over left to predict.", next_over)

    return PredictionWindowResponse(
        cycle_number=cycle_number,
        innings=innings_number,
        over=next_over,
        is_open=True,
    )


def create_prediction(
    db: Session, user_id: UUID, match_id: UUID, payload: PredictionCreate
) -> Prediction:
    # The match-row lock is shared with persist_delivery. This serializes a
    # submission with the first persisted delivery of the target over.
    window = get_prediction_window(db, match_id, lock_match=True)
    if not window.is_open:
        raise ValueError(window.reason or "Predictions are locked.")
    if (
        payload.cycle_number != window.cycle_number
        or payload.innings != window.innings
    ):
        raise ValueError("The target innings is no longer active. Refresh the prediction window.")
    if payload.over != window.over:
        if payload.over < window.over:
            reason = (
                f"Prediction window for over {payload.over} has closed. "
                f"Over {window.over} is next."
            )
        else:
            reason = f"Only the next upcoming over ({window.over}) is open for predictions."
        raise ValueError(reason)

    prediction = Prediction(
        user_id=user_id,
        match_id=match_id,
        cycle_number=payload.cycle_number,
        innings=payload.innings,
        over=payload.over,
        bucket=payload.bucket,
    )
    db.add(prediction)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise
    db.refresh(prediction)
    return prediction
