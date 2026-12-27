from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.auth import require_admin
from app.db.session import get_db
from app.models import BallCommentary, Match, User
from app.schemas.match import MatchSummary
from app.services.ball_commentary_worker import ball_commentary_worker
from app.services.match_service import DEMO_MATCH_ID, get_match, list_matches

DbSession = Annotated[Session, Depends(get_db)]
AdminUser = Annotated[User, Depends(require_admin)]

matches_router = APIRouter(prefix="/api/matches", tags=["matches"])


@matches_router.get("", response_model=list[MatchSummary])
def read_matches(db: DbSession) -> list[MatchSummary]:
    return [
        MatchSummary(
            id=match.id,
            is_demo=match.id == DEMO_MATCH_ID,
            title=match.title,
            team_a=match.team_a,
            team_b=match.team_b,
            status=match.status,
            overs_per_innings=match.overs_per_innings,
            current_innings_number=match.current_innings_number,
            is_paused=match.is_paused,
        )
        for match in list_matches(db)
    ]


@matches_router.get("/{match_id}", response_model=MatchSummary)
def read_match(match_id: UUID, db: DbSession) -> MatchSummary:
    match = get_match(db, match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    return MatchSummary(
        id=match.id,
        is_demo=match.id == DEMO_MATCH_ID,
        title=match.title,
        team_a=match.team_a,
        team_b=match.team_b,
        status=match.status,
        overs_per_innings=match.overs_per_innings,
        current_innings_number=match.current_innings_number,
        is_paused=match.is_paused,
    )


class MatchPauseRequest(BaseModel):
    paused: bool


@matches_router.patch("/{match_id}/pause", response_model=MatchSummary)
def set_match_paused(
    match_id: UUID, payload: MatchPauseRequest, db: DbSession, _admin: AdminUser
) -> MatchSummary:
    match = db.scalar(select(Match).where(Match.id == match_id).with_for_update())
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    if match_id != DEMO_MATCH_ID:
        raise HTTPException(status_code=422, detail="Only the demo match can be paused here.")

    if not payload.paused:
        db.execute(
            update(BallCommentary)
            .where(BallCommentary.match_id == match_id, BallCommentary.status == "failed")
            .values(
                status="pending",
                text=None,
                error_message=None,
                error_status_code=None,
                generated_at=None,
            )
        )
    match.is_paused = payload.paused
    db.commit()
    db.refresh(match)
    if not payload.paused:
        ball_commentary_worker.notify()
    return MatchSummary(
        id=match.id,
        is_demo=True,
        title=match.title,
        team_a=match.team_a,
        team_b=match.team_b,
        status=match.status,
        overs_per_innings=match.overs_per_innings,
        current_innings_number=match.current_innings_number,
        is_paused=match.is_paused,
    )
