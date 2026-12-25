from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.scoreboard import ScoreboardResponse
from app.services.match_service import get_match
from app.services.scoreboard_service import get_scoreboard

DbSession = Annotated[Session, Depends(get_db)]

scoreboard_router = APIRouter(prefix="/api/matches", tags=["scoreboard"])


@scoreboard_router.get("/{match_id}/scoreboard", response_model=ScoreboardResponse)
def read_scoreboard(match_id: UUID, db: DbSession) -> ScoreboardResponse:
    match = get_match(db, match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    return ScoreboardResponse.model_validate(get_scoreboard(db, match))
