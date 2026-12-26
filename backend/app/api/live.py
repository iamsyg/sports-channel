import asyncio
import json
import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.session import get_session_factory
from app.models import Ball
from app.schemas.ball import BallHistoryItem
from app.services.ball_service import get_ball_history
from app.services.live_connection_manager import live_connection_manager
from app.services.match_service import get_match

logger = logging.getLogger(__name__)
live_router = APIRouter(tags=["live"])
SessionFactory = Annotated[sessionmaker[Session], Depends(get_session_factory)]


class FutureReplayCursor(ValueError):
    """Raised when a client cursor is ahead of the match's latest stored ball."""


def _load_replay(
    session_factory: sessionmaker[Session],
    match_id: UUID,
    since: int,
) -> list[dict[str, object]]:
    with session_factory() as db:
        latest_seq = db.scalar(
            select(func.coalesce(func.max(Ball.seq), 0)).where(Ball.match_id == match_id)
        )
        if since > latest_seq:
            raise FutureReplayCursor("Replay cursor is ahead of the match")
        balls = get_ball_history(db, match_id, since)
        return [
            {
                "type": "ball",
                "seq": item.seq,
                "ball": item.model_dump(mode="json"),
            }
            for item in (BallHistoryItem.from_ball(ball) for ball in balls)
        ]


@live_router.websocket("/ws")
async def match_live(
    websocket: WebSocket,
    match_id: Annotated[UUID, Query(alias="matchId")],
    session_factory: SessionFactory,
    since: Annotated[int, Query(ge=0)] = 0,
) -> None:
    """Replay stored balls after ``since`` and hand off to live delivery without a gap."""
    with session_factory() as db:
        match = get_match(db, match_id)
    if match is None:
        await websocket.close(code=1008, reason="Match not found")
        return

    await live_connection_manager.begin_replay(match_id, websocket, since)
    try:
        try:
            replay_events = await asyncio.to_thread(_load_replay, session_factory, match_id, since)
        except FutureReplayCursor:
            await websocket.close(code=1008, reason="Replay cursor is ahead of the match")
            return
        except Exception:
            logger.exception("Unable to load WebSocket replay")
            await websocket.close(code=1011, reason="Replay is temporarily unavailable")
            return

        if not await live_connection_manager.finish_replay(match_id, websocket, replay_events):
            return
        while True:
            message = await websocket.receive_text()
            try:
                control = json.loads(message)
            except json.JSONDecodeError:
                continue
            if isinstance(control, dict) and control.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        await live_connection_manager.disconnect(match_id, websocket)
