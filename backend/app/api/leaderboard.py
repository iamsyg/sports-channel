from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.leaderboard import LeaderboardResponse
from app.services.leaderboard_service import get_leaderboard
from app.services.match_service import get_match

DbSession = Annotated[Session, Depends(get_db)]

leaderboard_router = APIRouter(prefix="/api/matches", tags=["leaderboard"])


@leaderboard_router.get("/{match_id}/leaderboard", response_model=LeaderboardResponse)
def read_match_leaderboard(match_id: UUID, db: DbSession) -> LeaderboardResponse:
    if get_match(db, match_id) is None:
        raise HTTPException(status_code=404, detail="Match not found")
    return get_leaderboard(db, match_id)
