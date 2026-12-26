from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class MatchSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    is_demo: bool
    title: str
    team_a: str
    team_b: str
    status: Literal["scheduled", "live", "completed"]
    overs_per_innings: int
    current_innings_number: int | None
    is_paused: bool
