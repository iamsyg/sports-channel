from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.auth import require_admin
from app.db.session import get_db
from app.models import BallCommentary, Match, User
from app.schemas.simulation import SimulationStatusResponse
from app.services.ball_commentary_worker import ball_commentary_worker
from app.services.demo_simulator import demo_simulator
from app.services.match_service import DEMO_MATCH_ID

DbSession = Annotated[Session, Depends(get_db)]
AdminUser = Annotated[User, Depends(require_admin)]

simulation_router = APIRouter(prefix="/api/matches", tags=["simulation"])


@simulation_router.post("/{match_id}/simulate", response_model=SimulationStatusResponse)
async def request_simulation(
    match_id: UUID,
    request: Request,
    db: DbSession,
    _admin: AdminUser,
) -> SimulationStatusResponse:
    if match_id != DEMO_MATCH_ID:
        raise HTTPException(status_code=422, detail="Only the demo match can be simulated here.")

    match = db.get(Match, match_id, with_for_update=True)
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    if match.status != "live":
        raise HTTPException(status_code=409, detail="Only a live demo match can be simulated.")

    if match.is_paused:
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
        match.is_paused = False
        db.commit()

    ball_commentary_worker.notify()
    await demo_simulator.start(request.app)
    return SimulationStatusResponse(
        match_id=match_id,
        simulator_running=True,
        match_paused=False,
    )
