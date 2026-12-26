import uuid
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.match import Match
    from app.models.user import User


class Prediction(Base, TimestampMixin):
    __tablename__ = "predictions"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "match_id",
            "cycle_number",
            "innings",
            "over",
            name="uq_prediction_user_match_cycle_over",
        ),
        CheckConstraint("cycle_number > 0", name="positive_cycle_number"),
        CheckConstraint("innings IN (1, 2)", name="valid_innings"),
        CheckConstraint("over > 0", name="positive_over"),
        CheckConstraint("bucket IN ('0-5', '6-10', '11+')", name="valid_bucket"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    match_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    cycle_number: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    innings: Mapped[int] = mapped_column(Integer, nullable=False)
    over: Mapped[int] = mapped_column(Integer, nullable=False)
    bucket: Mapped[str] = mapped_column(String(5), nullable=False)

    user: Mapped["User"] = relationship()
    match: Mapped["Match"] = relationship()
