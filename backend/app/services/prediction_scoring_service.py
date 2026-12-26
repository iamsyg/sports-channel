from uuid import UUID

from sqlalchemy import case, func, select, update
from sqlalchemy.orm import Session

from app.models.ball import Ball
from app.models.innings import Innings
from app.models.prediction import Prediction

BUCKET_ORDER = {"0-5": 0, "6-10": 1, "11+": 2}


def bucket_for_runs(runs: int) -> str:
    if runs < 0:
        raise ValueError("Runs cannot be negative.")
    if runs <= 5:
        return "0-5"
    if runs <= 10:
        return "6-10"
    return "11+"


def points_for_prediction(predicted: str, actual: str) -> int:
    distance = abs(BUCKET_ORDER[predicted] - BUCKET_ORDER[actual])
    if distance == 0:
        return 10
    if distance == 1:
        return 3
    return 0


def score_completed_over(
    db: Session,
    *,
    match_id: UUID,
    cycle_number: int,
    innings_number: int,
    over: int,
) -> int:
    """Score target-over predictions once; returns rows newly scored."""
    actual_runs, legal_deliveries = db.execute(
        select(
            func.coalesce(func.sum(Ball.runs_off_bat + Ball.extra_runs), 0),
            func.coalesce(func.sum(case((Ball.is_legal.is_(True), 1), else_=0)), 0),
        )
        .join(Innings, Ball.innings_id == Innings.id)
        .where(
            Ball.match_id == match_id,
            Ball.over_number == over - 1,
            Innings.cycle_number == cycle_number,
            Innings.innings_number == innings_number,
        )
    ).one()
    if legal_deliveries < 6:
        return 0
    actual_bucket = bucket_for_runs(actual_runs or 0)
    submitted = db.execute(
        select(Prediction.id, Prediction.bucket).where(
            Prediction.match_id == match_id,
            Prediction.cycle_number == cycle_number,
            Prediction.innings == innings_number,
            Prediction.over == over,
        )
    )

    scored_count = 0
    for prediction_id, predicted_bucket in submitted:
        result = db.execute(
            update(Prediction)
            .where(Prediction.id == prediction_id, Prediction.scored_at.is_(None))
            .values(
                actual_runs=actual_runs,
                actual_bucket=actual_bucket,
                points=points_for_prediction(predicted_bucket, actual_bucket),
                scored_at=func.now(),
            )
        )
        scored_count += result.rowcount or 0
    return scored_count
