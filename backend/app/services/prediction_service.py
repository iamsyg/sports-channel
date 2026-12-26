from uuid import UUID

from sqlalchemy import select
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
    cycle_number: int,
    innings_number: int,
    over: int,
    lock_match: bool = False,
) -> PredictionWindowResponse:
    statement = select(Match).where(Match.id == match_id)
    if lock_match:
        statement = statement.with_for_update()
    match = db.scalar(statement)
    if match is None:
        raise LookupError("Match not found.")

    def closed(reason: str) -> PredictionWindowResponse:
        return PredictionWindowResponse(
            cycle_number=cycle_number,
            innings=innings_number,
            over=over,
            is_open=False,
            reason=reason,
        )

    if match.status != "live":
        return closed("Predictions are closed because the match is not live.")
    if cycle_number != match.current_cycle_number or innings_number != match.current_innings_number:
        return closed("Predictions are only open for the active innings.")
    if over > match.overs_per_innings:
        return closed("The innings has no more overs to predict.")

    innings = db.scalar(
        select(Innings).where(
            Innings.match_id == match_id,
            Innings.cycle_number == cycle_number,
            Innings.innings_number == innings_number,
        )
    )
    if innings is None or innings.is_completed:
        return closed("Predictions are closed because the innings is complete.")

    current_over = innings.legal_balls // 6 + 1
    if over != current_over:
        return closed("Predictions are only open for the current over.")

    first_delivery = db.scalar(
        select(Ball.id)
        .where(Ball.innings_id == innings.id, Ball.over_number == over - 1)
        .limit(1)
    )
    if first_delivery is not None:
        return closed("The over has started; predictions are locked.")

    return PredictionWindowResponse(
        cycle_number=cycle_number,
        innings=innings_number,
        over=over,
        is_open=True,
    )


def create_prediction(
    db: Session, user_id: UUID, match_id: UUID, payload: PredictionCreate
) -> Prediction:
    # The match-row lock is shared with persist_delivery. This serializes a
    # submission with the first persisted delivery of the target over.
    window = get_prediction_window(
        db,
        match_id,
        cycle_number=payload.cycle_number,
        innings_number=payload.innings,
        over=payload.over,
        lock_match=True,
    )
    if not window.is_open:
        raise ValueError(window.reason or "Predictions are locked.")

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
