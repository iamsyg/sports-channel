from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from redis import Redis
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.chat import ChatMessageCreate, ChatMessageResponse
from app.services.chat_moderation import (
    ChatModeratorDependency,
    ModerationUnavailable,
)
from app.services.chat_rate_limiter import (
    RateLimiterUnavailable,
    RateLimitExceeded,
    enforce_chat_rate_limit,
    get_redis_client,
)
from app.services.chat_service import create_chat_message, get_chat_history
from app.services.live_connection_manager import live_connection_manager
from app.services.match_service import get_match

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
RedisClient = Annotated[Redis, Depends(get_redis_client)]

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
    redis: RedisClient,
    moderator: ChatModeratorDependency,
) -> ChatMessageResponse:
    if get_match(db, match_id) is None:
        raise HTTPException(status_code=404, detail="Match not found")
    try:
        enforce_chat_rate_limit(str(user.id), redis)
    except RateLimitExceeded as exc:
        retry_after_seconds = max(1, (exc.retry_after_ms + 999) // 1000)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="You're sending messages too quickly. Please wait before trying again.",
            headers={"Retry-After": str(retry_after_seconds)},
        ) from exc
    except RateLimiterUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Chat is temporarily unavailable. Please try again shortly.",
            headers={"Retry-After": "2"},
        ) from exc
    try:
        moderation = moderator.moderate(payload.text)
    except ModerationUnavailable as exc:
        detail = exc.message
        if exc.status_code is not None and f"HTTP {exc.status_code}" not in detail:
            detail = f"{detail} (HTTP {exc.status_code})"
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Chat moderation LLM error: {detail}",
            headers={"Retry-After": "2"},
        ) from exc
    if not moderation.approved:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="This message was rejected by chat moderation. Please edit it and try again.",
        )
    message = create_chat_message(db, match_id=match_id, user=user, payload=payload)
    live_connection_manager.publish_chat(message.model_dump(mode="json"))
    return message
