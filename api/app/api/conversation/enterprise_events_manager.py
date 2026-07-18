from fastapi import WebSocket

from app.api.conversation.keyed_websocket_manager import KeyedWebSocketManager


class EnterpriseEventsManager(KeyedWebSocketManager):
    def __init__(self) -> None:
        super().__init__("Failed to send enterprise WS message: %s")

    def connect(self, websocket: WebSocket, enterprise_id: str) -> None:
        super().connect(websocket, enterprise_id)

    def disconnect(self, websocket: WebSocket, enterprise_id: str) -> None:
        super().disconnect(websocket, enterprise_id)

    async def broadcast(self, message: dict, enterprise_id: str) -> None:
        await super().broadcast(message, enterprise_id)


manager = EnterpriseEventsManager()
