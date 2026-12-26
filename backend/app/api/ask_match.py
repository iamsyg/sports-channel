from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.ask_match import AskMatchDataRequest, AskMatchDataResponse
from app.services.ask_match_data_service import answer_match_data_question
from app.services.match_service import get_match

DbSession = Annotated[Session, Depends(get_db)]

ask_match_router = APIRouter(prefix="/api/matches", tags=["ask-match"])


@ask_match_router.post("/{match_id}/ask/data", response_model=AskMatchDataResponse)
def ask_match_data(
    match_id: UUID, payload: AskMatchDataRequest, db: DbSession
) -> AskMatchDataResponse:
    match = get_match(db, match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    return answer_match_data_question(db, match, payload.question)
