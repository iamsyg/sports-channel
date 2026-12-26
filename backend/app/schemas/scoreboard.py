from uuid import UUID

from pydantic import BaseModel


class InningsScoreResponse(BaseModel):
    cycle_number: int
    innings_number: int
    batting_team: str
    runs: int
    batter_runs: int
    extras: int
    wickets: int
    legal_balls: int
    recorded_deliveries: int
    overs: str
    run_rate: float
    is_completed: bool


class ScoreboardResponse(BaseModel):
    match_id: UUID
    current_cycle_number: int
    current_innings_number: int | None
    innings: list[InningsScoreResponse]
