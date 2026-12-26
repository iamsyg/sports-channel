from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.prediction import Prediction
from app.models.user import User
from app.schemas.leaderboard import LeaderboardEntry, LeaderboardResponse


def get_leaderboard(db: Session, match_id: UUID) -> LeaderboardResponse:
    scored_count = func.sum(case((Prediction.scored_at.is_not(None), 1), else_=0))
    correct_count = func.sum(case((Prediction.points == 10, 1), else_=0))
    rows = db.execute(
        select(
            User.id,
            User.display_name,
            func.coalesce(func.sum(Prediction.points), 0),
            func.count(Prediction.id),
            scored_count,
            correct_count,
        )
        .join(Prediction, Prediction.user_id == User.id)
        .where(Prediction.match_id == match_id)
        .group_by(User.id, User.display_name)
        .order_by(
            func.coalesce(func.sum(Prediction.points), 0).desc(),
            func.lower(User.display_name).asc(),
            User.id.asc(),
        )
    ).all()
    return LeaderboardResponse(
        match_id=match_id,
        entries=[
            LeaderboardEntry(
                rank=rank,
                user_id=user_id,
                fan_name=display_name,
                points=points,
                prediction_count=prediction_count,
                scored_count=scored or 0,
                correct_count=correct or 0,
            )
            for rank, (
                user_id,
                display_name,
                points,
                prediction_count,
                scored,
                correct,
            ) in enumerate(rows, start=1)
        ],
    )
