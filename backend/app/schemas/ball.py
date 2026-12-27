from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.ball import Ball


class BallHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    match_id: UUID
    innings_id: UUID
    cycle_number: int
    innings_number: int
    batting_team: str
    seq: int
    over_number: int
    ball_in_over: int
    runs_off_bat: int
    extra_runs: int
    extra_type: Literal["wide", "no_ball", "bye", "leg_bye"] | None
    is_legal: bool
    is_wicket: bool
    wicket_type: str | None
    batter_name: str
    bowler_name: str
    commentary: str | None
    ai_commentary: str | None = None
    ai_commentary_status: Literal["pending", "generating", "complete", "failed"] | None = None
    ai_commentary_error: str | None = None
    ai_commentary_error_status_code: int | None = None
    created_at: datetime

    @classmethod
    def from_ball(cls, ball: Ball) -> "BallHistoryItem":
        ai_commentary = ball.ai_commentary
        return cls(
            id=ball.id,
            match_id=ball.match_id,
            innings_id=ball.innings_id,
            cycle_number=ball.innings.cycle_number,
            innings_number=ball.innings.innings_number,
            batting_team=ball.innings.batting_team,
            seq=ball.seq,
            over_number=ball.over_number,
            ball_in_over=ball.ball_in_over,
            runs_off_bat=ball.runs_off_bat,
            extra_runs=ball.extra_runs,
            extra_type=ball.extra_type,
            is_legal=ball.is_legal,
            is_wicket=ball.is_wicket,
            wicket_type=ball.wicket_type,
            batter_name=ball.batter_name,
            bowler_name=ball.bowler_name,
            commentary=ball.commentary,
            ai_commentary=ai_commentary.text if ai_commentary else None,
            ai_commentary_status=ai_commentary.status if ai_commentary else None,
            ai_commentary_error=ai_commentary.error_message if ai_commentary else None,
            ai_commentary_error_status_code=(
                ai_commentary.error_status_code if ai_commentary else None
            ),
            created_at=ball.created_at,
        )


class BallHistoryResponse(BaseModel):
    balls: list[BallHistoryItem]
