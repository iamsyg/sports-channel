from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PredictionCreate(BaseModel):
    innings: int = Field(ge=1, le=2)
    over: int = Field(ge=1)
    bucket: Literal["0-5", "6-10", "11+"]


class PredictionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    match_id: UUID
    innings: int
    over: int
    bucket: str
    created_at: datetime
