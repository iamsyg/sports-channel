from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.prediction import Prediction
from app.schemas.prediction import PredictionCreate


def create_prediction(
    db: Session, user_id: UUID, match_id: UUID, payload: PredictionCreate
) -> Prediction:
    prediction = Prediction(
        user_id=user_id,
        match_id=match_id,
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
