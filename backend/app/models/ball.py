import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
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
    from app.models.ball_commentary import BallCommentary
    from app.models.innings import Innings
    from app.models.match import Match


class Ball(Base):
    """Append-only ball event.

    `seq` increases monotonically per `match_id` across innings because the
    WebSocket live stream and replay contract is match-scoped.
    """

    __tablename__ = "balls"
    __table_args__ = (
        UniqueConstraint("match_id", "seq", name="uq_balls_match_id_seq"),
        CheckConstraint("seq > 0", name="positive_seq"),
        CheckConstraint("over_number >= 0", name="non_negative_over_number"),
        CheckConstraint("ball_in_over >= 1", name="positive_ball_in_over"),
        CheckConstraint(
            "runs_off_bat >= 0 AND runs_off_bat <= 6",
            name="valid_runs_off_bat",
        ),
        CheckConstraint("extra_runs >= 0", name="non_negative_extra_runs"),
        CheckConstraint(
            "extra_type IS NULL OR extra_type IN ('wide', 'no_ball', 'bye', 'leg_bye')",
            name="valid_extra_type",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    match_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("matches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    innings_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("innings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    over_number: Mapped[int] = mapped_column(Integer, nullable=False)
    ball_in_over: Mapped[int] = mapped_column(Integer, nullable=False)
    runs_off_bat: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    extra_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    extra_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    is_legal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_wicket: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    wicket_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    batter_name: Mapped[str] = mapped_column(String(100), nullable=False)
    bowler_name: Mapped[str] = mapped_column(String(100), nullable=False)
    commentary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    match: Mapped["Match"] = relationship(back_populates="balls")
    innings: Mapped["Innings"] = relationship(back_populates="balls")
    ai_commentary: Mapped["BallCommentary | None"] = relationship(
        back_populates="ball",
        uselist=False,
        cascade="all, delete-orphan",
    )
