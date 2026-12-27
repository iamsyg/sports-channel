import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.ask_match import (
    AskMatchAnswerResponse,
    AskMatchDataRequest,
    AskMatchDataResponse,
)
from app.services.ask_match_answer_service import (
    AskMatchAnswerUnavailable,
    get_ask_match_answer_service,
)
from app.services.ask_match_data_service import answer_match_data_question
from app.services.match_service import get_match

DbSession = Annotated[Session, Depends(get_db)]
logger = logging.getLogger(__name__)

ask_match_router = APIRouter(prefix="/api/matches", tags=["ask-match"])


@ask_match_router.post("/{match_id}/ask/data", response_model=AskMatchDataResponse)
def ask_match_data(
    match_id: UUID, payload: AskMatchDataRequest, db: DbSession
) -> AskMatchDataResponse:
    match = get_match(db, match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    return answer_match_data_question(db, match, payload.question)


@ask_match_router.post("/{match_id}/ask", response_model=AskMatchAnswerResponse)
def ask_match(
    match_id: UUID, payload: AskMatchDataRequest, db: DbSession
) -> AskMatchAnswerResponse:
    match = get_match(db, match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")

    retrieved = answer_match_data_question(db, match, payload.question)
    if not retrieved.supported or not retrieved.facts:
        return AskMatchAnswerResponse(
            answer=retrieved.reason or "The recorded match data does not provide that answer."
        )

    try:
        answer = get_ask_match_answer_service().answer(payload.question, retrieved.facts)
    except AskMatchAnswerUnavailable as exc:
        logger.warning(
            "Ask Match answer generation failed",
            extra={
                "match_id": str(match_id),
                "error_type": type(exc).__name__,
                "status_code": exc.status_code,
            },
        )
        detail = exc.message
        if exc.status_code is not None and f"HTTP {exc.status_code}" not in detail:
            detail = f"{detail} (HTTP {exc.status_code})"
        raise HTTPException(
            status_code=503,
            detail=f"Ask Match LLM error: {detail}",
        ) from exc
    return AskMatchAnswerResponse(answer=answer)
