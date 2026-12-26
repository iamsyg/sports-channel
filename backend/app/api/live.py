from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session, sessionmaker

from app.db.session import get_session_factory
from app.services.live_connection_manager import live_connection_manager
from app.services.match_service import get_match

live_router = APIRouter(tags=["live"])
SessionFactory = Annotated[sessionmaker[Session], Depends(get_session_factory)]


@live_router.websocket("/ws")
async def match_live(
    websocket: WebSocket,
    match_id: Annotated[UUID, Query(alias="matchId")],
    session_factory: SessionFactory,
    since: Annotated[int, Query(ge=0)] = 0,
) -> None:
    """Stream new committed balls for one match; replay is handled by feature 12."""
    del since  # Accepted now so clients can use the stable replay-ready contract.
    with session_factory() as db:
        match = get_match(db, match_id)
    if match is None:
        await websocket.close(code=1008, reason="Match not found")
        return

    await live_connection_manager.connect(match_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        live_connection_manager.disconnect(match_id, websocket)
