from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.ball import BallHistoryItem, BallHistoryResponse
from app.services.ball_service import get_ball_history
from app.services.match_service import get_match

DbSession = Annotated[Session, Depends(get_db)]
SinceSequence = Annotated[int, Query(ge=0)]

balls_router = APIRouter(prefix="/api/matches", tags=["balls"])


@balls_router.get("/{match_id}/balls", response_model=BallHistoryResponse)
def read_ball_history(
    match_id: UUID,
    db: DbSession,
    since: SinceSequence = 0,
) -> BallHistoryResponse:
    match = get_match(db, match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    balls = get_ball_history(db, match_id, since)
    return BallHistoryResponse(balls=[BallHistoryItem.from_ball(ball) for ball in balls])
