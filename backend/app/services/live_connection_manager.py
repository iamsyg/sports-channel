import asyncio
import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from uuid import UUID

from fastapi import WebSocket

from app.schemas.ball import BallHistoryItem
from app.schemas.commentary import BallCommentaryResponse
from app.services.runtime_metrics import runtime_metrics

logger = logging.getLogger(__name__)
LiveEvent = dict[str, object]
WEBSOCKET_SEND_TIMEOUT_SECONDS = 5.0
MAX_BUFFERED_BALL_EVENTS = 512
MAX_BUFFERED_AUX_EVENTS = 256


@dataclass
class LiveClient:
    websocket: WebSocket
    last_sent_seq: int
    is_replaying: bool = True
    buffered_events: dict[int, LiveEvent] = field(default_factory=dict)
    buffered_chat_events: list[LiveEvent] = field(default_factory=list)
    buffered_commentary_events: list[LiveEvent] = field(default_factory=list)


class LiveConnectionManager:
    """Tracks match WebSockets and hands replay into the ordered live stream."""

    def __init__(self) -> None:
        self._connections: dict[UUID, dict[WebSocket, LiveClient]] = defaultdict(dict)
        self._locks: dict[UUID, asyncio.Lock] = {}
        self._loop: asyncio.AbstractEventLoop | None = None
        self._broadcast_tails: dict[UUID, asyncio.Task[None]] = {}

    def _lock_for(self, match_id: UUID) -> asyncio.Lock:
        lock = self._locks.get(match_id)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[match_id] = lock
        return lock

    @property
    def connection_count(self) -> int:
        return sum(len(clients) for clients in self._connections.values())

    async def begin_replay(
        self,
        match_id: UUID,
        websocket: WebSocket,
        since: int,
    ) -> None:
        await websocket.accept()
        self._loop = asyncio.get_running_loop()
        async with self._lock_for(match_id):
            self._connections[match_id][websocket] = LiveClient(
                websocket=websocket,
                last_sent_seq=since,
            )
            runtime_metrics.set_live_connections(self.connection_count)

    async def finish_replay(
        self,
        match_id: UUID,
        websocket: WebSocket,
        replay_events: list[LiveEvent],
    ) -> bool:
        async with self._lock_for(match_id):
            client = self._connections.get(match_id, {}).get(websocket)
            if client is None:
                return False

            ordered = {
                int(event["seq"]): event
                for event in replay_events
                if isinstance(event.get("seq"), int) and int(event["seq"]) > client.last_sent_seq
            }
            ordered.update(client.buffered_events)
            events = (
                [ordered[seq] for seq in sorted(ordered)]
                + client.buffered_chat_events
                + client.buffered_commentary_events
            )
            runtime_metrics.record_replay(len(events))
            succeeded = await self._send_events(client, events)
            if not succeeded:
                self._remove_client(match_id, websocket)
                return False

            client.buffered_events.clear()
            client.buffered_chat_events.clear()
            client.buffered_commentary_events.clear()
            client.is_replaying = False
            return True

    async def disconnect(self, match_id: UUID, websocket: WebSocket) -> None:
        async with self._lock_for(match_id):
            self._remove_client(match_id, websocket)

    def _remove_client(self, match_id: UUID, websocket: WebSocket) -> None:
        clients = self._connections.get(match_id)
        if clients is None:
            return
        clients.pop(websocket, None)
        runtime_metrics.set_live_connections(self.connection_count)
        if not clients:
            self._connections.pop(match_id, None)

    def _evict_overloaded_client(self, match_id: UUID, client: LiveClient) -> None:
        self._remove_client(match_id, client.websocket)
        asyncio.create_task(self._close_overloaded(client.websocket))

    @staticmethod
    async def _close_overloaded(websocket: WebSocket) -> None:
        try:
            await websocket.close(code=1013, reason="Live replay buffer exceeded capacity")
        except Exception:
            pass

    def publish_committed(self, match_id: UUID, event: LiveEvent) -> None:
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

    def publish_chat(self, message: dict[str, object]) -> None:
        match_id = message.get("match_id")
        if not isinstance(match_id, str):
            return
        try:
            parsed_match_id = UUID(match_id)
        except ValueError:
            return
        self.publish_committed(parsed_match_id, {"type": "chat", "message": message})

    def publish_commentary(self, commentary: BallCommentaryResponse) -> None:
        self.publish_committed(
            commentary.match_id,
            {
                "type": "commentary",
                "match_id": str(commentary.match_id),
                "seq": commentary.ball_seq,
                "status": commentary.status,
                "text": commentary.text,
                "error_message": commentary.error_message,
                "error_status_code": commentary.error_status_code,
            },
        )

    def _schedule_broadcast(self, match_id: UUID, event: LiveEvent) -> None:
        previous = self._broadcast_tails.get(match_id)
        task = asyncio.create_task(self._broadcast_after(previous, match_id, event))
        self._broadcast_tails[match_id] = task
        task.add_done_callback(lambda completed: self._clear_broadcast_tail(match_id, completed))

    def _clear_broadcast_tail(self, match_id: UUID, task: asyncio.Task[None]) -> None:
        if self._broadcast_tails.get(match_id) is task:
            self._broadcast_tails.pop(match_id, None)

    async def _broadcast_after(
        self,
        previous: asyncio.Task[None] | None,
        match_id: UUID,
        event: LiveEvent,
    ) -> None:
        started = time.perf_counter()
        if previous is not None:
            try:
                await previous
            except Exception:
                logger.exception("Previous live broadcast failed")
        try:
            await self._broadcast(match_id, event)
        finally:
            runtime_metrics.record_broadcast((time.perf_counter() - started) * 1000)

    async def _broadcast(self, match_id: UUID, event: LiveEvent) -> None:
        if event.get("type") == "chat":
            await self._broadcast_chat(match_id, event)
            return
        if event.get("type") == "commentary":
            await self._broadcast_commentary(match_id, event)
            return

        seq = event.get("seq")
        if not isinstance(seq, int):
            return

        async with self._lock_for(match_id):
            clients = self._connections.get(match_id, {})
            live_clients: list[LiveClient] = []
            for client in tuple(clients.values()):
                if seq <= client.last_sent_seq:
                    continue
                if client.is_replaying:
                    if (
                        seq not in client.buffered_events
                        and len(client.buffered_events) >= MAX_BUFFERED_BALL_EVENTS
                    ):
                        self._evict_overloaded_client(match_id, client)
                    else:
                        client.buffered_events[seq] = event
                else:
                    live_clients.append(client)

            results = await asyncio.gather(
                *(self._send_events(client, [event]) for client in live_clients),
                return_exceptions=True,
            )
            for client, result in zip(live_clients, results, strict=True):
                if result is not True:
                    logger.info("Removing a WebSocket that failed to receive a ball event")
                    self._remove_client(match_id, client.websocket)

    async def _broadcast_chat(self, match_id: UUID, event: LiveEvent) -> None:
        async with self._lock_for(match_id):
            clients = self._connections.get(match_id, {})
            live_clients: list[LiveClient] = []
            for client in tuple(clients.values()):
                if client.is_replaying:
                    if len(client.buffered_chat_events) >= MAX_BUFFERED_AUX_EVENTS:
                        self._evict_overloaded_client(match_id, client)
                    else:
                        client.buffered_chat_events.append(event)
                else:
                    live_clients.append(client)

            results = await asyncio.gather(
                *(self._send_chat_event(client, event) for client in live_clients),
                return_exceptions=True,
            )
            for client, result in zip(live_clients, results, strict=True):
                if result is not True:
                    logger.info("Removing a WebSocket that failed to receive a chat event")
                    self._remove_client(match_id, client.websocket)

    async def _send_chat_event(self, client: LiveClient, event: LiveEvent) -> bool:
        try:
            await asyncio.wait_for(
                client.websocket.send_json(event), timeout=WEBSOCKET_SEND_TIMEOUT_SECONDS
            )
            return True
        except Exception:
            return False

    async def _broadcast_commentary(self, match_id: UUID, event: LiveEvent) -> None:
        async with self._lock_for(match_id):
            clients = self._connections.get(match_id, {})
            live_clients: list[LiveClient] = []
            for client in tuple(clients.values()):
                if client.is_replaying:
                    if len(client.buffered_commentary_events) >= MAX_BUFFERED_AUX_EVENTS:
                        self._evict_overloaded_client(match_id, client)
                    else:
                        client.buffered_commentary_events.append(event)
                else:
                    live_clients.append(client)

            results = await asyncio.gather(
                *(self._send_commentary_event(client, event) for client in live_clients),
                return_exceptions=True,
            )
            for client, result in zip(live_clients, results, strict=True):
                if result is not True:
                    logger.info("Removing a WebSocket that failed to receive commentary")
                    self._remove_client(match_id, client.websocket)

    async def _send_commentary_event(self, client: LiveClient, event: LiveEvent) -> bool:
        try:
            await asyncio.wait_for(
                client.websocket.send_json(event), timeout=WEBSOCKET_SEND_TIMEOUT_SECONDS
            )
            return True
        except Exception:
            return False

    async def _send_events(self, client: LiveClient, events: list[LiveEvent]) -> bool:
        for event in events:
            if event.get("type") == "chat":
                if not await self._send_chat_event(client, event):
                    return False
                continue
            if event.get("type") == "commentary":
                if not await self._send_commentary_event(client, event):
                    return False
                continue
            seq = event.get("seq")
            if not isinstance(seq, int) or seq <= client.last_sent_seq:
                continue
            try:
                await asyncio.wait_for(
                    client.websocket.send_json(event), timeout=WEBSOCKET_SEND_TIMEOUT_SECONDS
                )
            except Exception:
                return False
            client.last_sent_seq = seq
        return True


live_connection_manager = LiveConnectionManager()
