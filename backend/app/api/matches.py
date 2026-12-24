from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.match import MatchSummary
from app.services.match_service import get_match, list_matches

DbSession = Annotated[Session, Depends(get_db)]

matches_router = APIRouter(prefix="/api/matches", tags=["matches"])


@matches_router.get("", response_model=list[MatchSummary])
def read_matches(db: DbSession) -> list[MatchSummary]:
    return [MatchSummary.model_validate(match) for match in list_matches(db)]


@matches_router.get("/{match_id}", response_model=MatchSummary)
def read_match(match_id: UUID, db: DbSession) -> MatchSummary:
    match = get_match(db, match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    return MatchSummary.model_validate(match)
