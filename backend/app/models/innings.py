import uuid
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.ball import Ball
    from app.models.match import Match


class Innings(Base, TimestampMixin):
    __tablename__ = "innings"
    __table_args__ = (
        UniqueConstraint(
            "match_id",
            "cycle_number",
            "innings_number",
            name="uq_innings_match_cycle_innings_number",
        ),
        CheckConstraint("cycle_number > 0", name="positive_cycle_number"),
        CheckConstraint("innings_number IN (1, 2)", name="valid_innings_number"),
        CheckConstraint("runs >= 0", name="non_negative_runs"),
        CheckConstraint("wickets >= 0 AND wickets <= 10", name="valid_wickets"),
        CheckConstraint("legal_balls >= 0", name="non_negative_legal_balls"),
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
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    cycle_number: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    batting_team: Mapped[str] = mapped_column(String(100), nullable=False)
    bowling_team: Mapped[str] = mapped_column(String(100), nullable=False)
    runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    wickets: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    legal_balls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    match: Mapped["Match"] = relationship(back_populates="innings")
    balls: Mapped[list["Ball"]] = relationship(
        back_populates="innings",
        order_by="Ball.seq",
        cascade="all, delete-orphan",
    )
