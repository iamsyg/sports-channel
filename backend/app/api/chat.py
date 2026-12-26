from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.chat import ChatMessageCreate, ChatMessageResponse
from app.services.chat_service import create_chat_message, get_chat_history
from app.services.live_connection_manager import live_connection_manager
from app.services.match_service import get_match

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]

chat_router = APIRouter(prefix="/api/matches", tags=["chat"])


@chat_router.get("/{match_id}/chat", response_model=list[ChatMessageResponse])
def read_chat_history(
    match_id: UUID,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[ChatMessageResponse]:
    if get_match(db, match_id) is None:
        raise HTTPException(status_code=404, detail="Match not found")
    return get_chat_history(db, match_id=match_id, limit=limit)


@chat_router.post(
    "/{match_id}/chat",
    response_model=ChatMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_chat_message(
    match_id: UUID,
    payload: ChatMessageCreate,
    db: DbSession,
    user: CurrentUser,
) -> ChatMessageResponse:
    if get_match(db, match_id) is None:
        raise HTTPException(status_code=404, detail="Match not found")
    message = create_chat_message(db, match_id=match_id, user=user, payload=payload)
    live_connection_manager.publish_chat(message.model_dump(mode="json"))
    return message
