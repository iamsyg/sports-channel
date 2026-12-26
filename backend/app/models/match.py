import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.ball import Ball
    from app.models.innings import Innings


class Match(Base, TimestampMixin):
    __tablename__ = "matches"
    __table_args__ = (
        CheckConstraint("status IN ('scheduled', 'live', 'completed')", name="valid_status"),
        CheckConstraint("overs_per_innings > 0", name="positive_overs_per_innings"),
        CheckConstraint(
            "current_innings_number IS NULL OR current_innings_number IN (1, 2)",
            name="valid_current_innings_number",
        ),
        CheckConstraint("current_cycle_number > 0", name="positive_current_cycle_number"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    team_a: Mapped[str] = mapped_column(String(100), nullable=False)
    team_b: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="scheduled")
    overs_per_innings: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    current_innings_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    current_cycle_number: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    is_paused: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )

    innings: Mapped[list["Innings"]] = relationship(
        back_populates="match",
        order_by="(Innings.cycle_number, Innings.innings_number)",
        cascade="all, delete-orphan",
    )
    balls: Mapped[list["Ball"]] = relationship(
        back_populates="match",
        order_by="Ball.seq",
        cascade="all, delete-orphan",
    )
