import asyncio
import logging
from collections import defaultdict
from uuid import UUID

from fastapi import WebSocket

from app.schemas.ball import BallHistoryItem

logger = logging.getLogger(__name__)


class LiveConnectionManager:
    """Tracks match WebSockets and broadcasts committed ball events in-process."""

    def __init__(self) -> None:
        self._connections: dict[UUID, set[WebSocket]] = defaultdict(set)
        self._loop: asyncio.AbstractEventLoop | None = None
        self._broadcast_tails: dict[UUID, asyncio.Task[None]] = {}

    async def connect(self, match_id: UUID, websocket: WebSocket) -> None:
        await websocket.accept()
        self._loop = asyncio.get_running_loop()
        self._connections[match_id].add(websocket)

    def disconnect(self, match_id: UUID, websocket: WebSocket) -> None:
        clients = self._connections.get(match_id)
        if clients is None:
            return
        clients.discard(websocket)
        if not clients:
            self._connections.pop(match_id, None)

    def publish_committed(self, match_id: UUID, event: dict[str, object]) -> None:
        """Schedule delivery from sync DB callers without blocking their transaction loop."""
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        try:
            loop.call_soon_threadsafe(self._schedule_broadcast, match_id, event)
        except RuntimeError:
            logger.debug("Live event skipped because the WebSocket loop has stopped")

    def publish_ball(self, ball: BallHistoryItem) -> None:
        self.publish_committed(
            ball.match_id,
            {"type": "ball", "seq": ball.seq, "ball": ball.model_dump(mode="json")},
        )

    def _schedule_broadcast(self, match_id: UUID, event: dict[str, object]) -> None:
        previous = self._broadcast_tails.get(match_id)
        task = asyncio.create_task(self._broadcast_after(previous, match_id, event))
        self._broadcast_tails[match_id] = task

    async def _broadcast_after(
        self,
        previous: asyncio.Task[None] | None,
        match_id: UUID,
        event: dict[str, object],
    ) -> None:
        if previous is not None:
            try:
                await previous
            except Exception:
                logger.exception("Previous live broadcast failed")
        await self._broadcast(match_id, event)

    async def _broadcast(self, match_id: UUID, event: dict[str, object]) -> None:
        clients = tuple(self._connections.get(match_id, ()))
        if not clients:
            return
        results = await asyncio.gather(
            *(client.send_json(event) for client in clients),
            return_exceptions=True,
        )
        for client, result in zip(clients, results, strict=True):
            if isinstance(result, BaseException):
                logger.info("Removing a WebSocket that failed to receive a ball event")
                self.disconnect(match_id, client)


live_connection_manager = LiveConnectionManager()
