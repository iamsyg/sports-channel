from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class BallCommentaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    match_id: UUID
    ball_seq: int
    status: Literal["pending", "generating", "complete", "failed"]
    text: str | None
    error_message: str | None = None
    error_status_code: int | None = None
    generated_at: datetime | None
