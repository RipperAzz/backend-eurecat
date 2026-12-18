"""WebSocket connection registry keyed by user_id."""

import logging
from collections import defaultdict
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class WebSocketManager:
    """Manages active WebSocket connections per user for real-time telemetry and alerts."""

    def __init__(self) -> None:
        self._connections: dict[int, list[WebSocket]] = defaultdict(list)

    async def connect(self, user_id: int, websocket: WebSocket) -> None:
        """Accept and register a WebSocket connection for a given user."""
        await websocket.accept()
        self._connections[user_id].append(websocket)
        logger.info("WebSocket connected for user_id=%s (active=%s)", user_id, len(self._connections[user_id]))

    def disconnect(self, user_id: int, websocket: WebSocket) -> None:
        """Remove a closed WebSocket connection for a given user."""
        sockets = self._connections.get(user_id)
        if not sockets:
            return
        if websocket in sockets:
            sockets.remove(websocket)
        if not sockets:
            self._connections.pop(user_id, None)
        logger.info("WebSocket disconnected for user_id=%s", user_id)

    def has_connections(self, user_id: int) -> bool:
        """Return True if at least one active WebSocket exists for user_id."""
        return bool(self._connections.get(user_id))

    async def send_to_user(self, user_id: int, payload: dict[str, Any]) -> bool:
        """Send a JSON payload to all active sockets of a user; returns True if delivered."""
        sockets = list(self._connections.get(user_id, []))
        if not sockets:
            return False

        delivered = False
        for ws in sockets:
            try:
                await ws.send_json(payload)
                delivered = True
            except Exception:
                logger.warning("Failed sending WS payload to user_id=%s; pruning socket", user_id)
                self.disconnect(user_id, ws)
        return delivered

    async def send_to_users(self, user_ids: list[int], payload: dict[str, Any]) -> list[int]:
        """Broadcast a JSON payload to a list of unique users and return delivered user IDs."""
        delivered_ids: list[int] = []
        for uid in dict.fromkeys(user_ids):
            if await self.send_to_user(uid, payload):
                delivered_ids.append(uid)
        return delivered_ids


ws_manager = WebSocketManager()
