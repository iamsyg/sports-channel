import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.ball import Ball


class BallCommentary(Base):
    __tablename__ = "ball_commentaries"
    __table_args__ = (
        UniqueConstraint("match_id", "ball_seq", name="uq_ball_commentaries_match_seq"),
        Index(
            "ix_ball_commentaries_status_created_match",
            "status",
            "created_at",
            "match_id",
            "ball_seq",
        ),
        CheckConstraint("ball_seq > 0", name="positive_ball_seq"),
        CheckConstraint(
            "status IN ('pending', 'generating', 'complete', 'failed')",
            name="valid_status",
        ),
        CheckConstraint(
            "(status = 'complete' AND text IS NOT NULL) OR (status != 'complete' AND text IS NULL)",
            name="valid_text_for_status",
        ),
        ForeignKeyConstraint(
            ["match_id", "ball_seq"],
            ["balls.match_id", "balls.seq"],
            ondelete="CASCADE",
            name="fk_ball_commentaries_match_ball",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    match_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    ball_seq: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    text: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    ball: Mapped["Ball"] = relationship(back_populates="ai_commentary")
