from uuid import UUID

from pydantic import BaseModel


class LeaderboardEntry(BaseModel):
    rank: int
    user_id: UUID
    fan_name: str
    points: int
    prediction_count: int
    scored_count: int
    correct_count: int


class LeaderboardResponse(BaseModel):
    match_id: UUID
    entries: list[LeaderboardEntry]
