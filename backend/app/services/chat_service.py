from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.chat_message import ChatMessage
from app.models.user import User
from app.schemas.chat import ChatMessageCreate, ChatMessageResponse


def create_chat_message(
    db: Session, *, match_id: UUID, user: User, payload: ChatMessageCreate
) -> ChatMessageResponse:
    message = ChatMessage(match_id=match_id, user_id=user.id, text=payload.text)
    db.add(message)
    db.commit()
    db.refresh(message)
    return ChatMessageResponse(
        id=message.id,
        match_id=message.match_id,
        user_id=message.user_id,
        sender_name=user.display_name,
        text=message.text,
        created_at=message.created_at,
    )


def get_chat_history(db: Session, *, match_id: UUID, limit: int) -> list[ChatMessageResponse]:
    rows = db.execute(
        select(ChatMessage, User.display_name)
        .join(User, User.id == ChatMessage.user_id)
        .where(ChatMessage.match_id == match_id)
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .limit(limit)
    ).all()
    return [
        ChatMessageResponse(
            id=message.id,
            match_id=message.match_id,
            user_id=message.user_id,
            sender_name=display_name,
            text=message.text,
            created_at=message.created_at,
        )
        for message, display_name in reversed(rows)
    ]
