from fastapi import WebSocket

from app.api.conversation.keyed_websocket_manager import KeyedWebSocketManager


class ConnectionManager(KeyedWebSocketManager):
    def __init__(self) -> None:
        super().__init__("Failed to send WS message to client: %s")

    def connect(self, websocket: WebSocket, conversation_id: str) -> None:
        super().connect(websocket, conversation_id)

    def disconnect(self, websocket: WebSocket, conversation_id: str) -> None:
        super().disconnect(websocket, conversation_id)

    async def broadcast(self, message: dict, conversation_id: str) -> None:
        await super().broadcast(message, conversation_id)


manager = ConnectionManager()
