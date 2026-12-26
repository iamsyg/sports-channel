from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.prediction import (
    PredictionCreate,
    PredictionResponse,
    PredictionWindowResponse,
)
from app.services.match_service import get_match
from app.services.prediction_service import create_prediction, get_prediction_window

DbSession = Annotated[Session, Depends(get_db)]
CurrentFan = Annotated[User, Depends(require_roles("fan"))]

predictions_router = APIRouter(prefix="/api/matches", tags=["predictions"])


@predictions_router.post(
    "/{match_id}/predictions",
    response_model=PredictionResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_prediction(match_id: UUID, payload: PredictionCreate, db: DbSession, fan: CurrentFan):
    match = get_match(db, match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    if payload.over > match.overs_per_innings:
        raise HTTPException(status_code=422, detail="Over is outside this match's innings")
    try:
        return create_prediction(db, fan.id, match_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A prediction was already submitted for this over.",
        ) from exc


@predictions_router.get(
    "/{match_id}/predictions/window",
    response_model=PredictionWindowResponse,
)
def read_prediction_window(
    match_id: UUID,
    db: DbSession,
    cycle_number: Annotated[int, Query(ge=1)],
    innings: Annotated[int, Query(ge=1, le=2)],
    over: Annotated[int, Query(ge=1)],
) -> PredictionWindowResponse:
    try:
        return get_prediction_window(
            db,
            match_id,
            cycle_number=cycle_number,
            innings_number=innings,
            over=over,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Match not found") from exc
