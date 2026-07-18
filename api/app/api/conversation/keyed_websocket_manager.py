import asyncio
import logging

from fastapi import WebSocket


class KeyedWebSocketManager:
    def __init__(self, send_failure_log_message: str) -> None:
        self.active_connections: dict[str, set[WebSocket]] = {}
        self._send_failure_log_message = send_failure_log_message
        self._logger = logging.getLogger(__name__)

    def connect(self, websocket: WebSocket, key: str) -> None:
        if key not in self.active_connections:
            self.active_connections[key] = set()
        self.active_connections[key].add(websocket)

    def disconnect(self, websocket: WebSocket, key: str) -> None:
        if key in self.active_connections:
            self.active_connections[key].discard(websocket)
            if not self.active_connections[key]:
                del self.active_connections[key]

    async def broadcast(self, message: dict, key: str) -> None:
        connections = tuple(self.active_connections.get(key, set()))
        if not connections:
            return

        results = await asyncio.gather(
            *(connection.send_json(message) for connection in connections),
            return_exceptions=True,
        )

        for connection, result in zip(connections, results, strict=False):
            if isinstance(result, Exception):
                self._logger.warning(self._send_failure_log_message, result)
                self.disconnect(connection, key)
