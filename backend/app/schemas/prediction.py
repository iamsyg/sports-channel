from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PredictionCreate(BaseModel):
    cycle_number: int = Field(default=1, ge=1)
    innings: int = Field(ge=1, le=2)
    over: int = Field(ge=1)
    bucket: Literal["0-5", "6-10", "11+"]


class PredictionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    match_id: UUID
    cycle_number: int
    innings: int
    over: int
    bucket: str
    actual_runs: int | None
    actual_bucket: str | None
    points: int | None
    scored_at: datetime | None
    created_at: datetime


class PredictionWindowResponse(BaseModel):
    cycle_number: int | None
    innings: int | None
    over: int | None
    is_open: bool
    reason: str | None = None
