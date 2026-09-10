from fastapi import WebSocket

from app.api.conversation.keyed_websocket_manager import KeyedWebSocketManager


class UserEventsManager(KeyedWebSocketManager):
    """
    Sockets keyed by user id rather than enterprise id.

    Notifications are per-recipient: the stored document has a `user_id` and
    `GET /notifications` is scoped by it. Broadcasting them on the
    enterprise-keyed channel sent every staff member's notification to every
    connected agent, including the customer message preview it carries, which
    put customer content in front of staff who are not on the conversation.
    """

    def __init__(self) -> None:
        super().__init__("Failed to send user WS message: %s")

    def connect(self, websocket: WebSocket, user_id: str) -> None:
        super().connect(websocket, user_id)

    def disconnect(self, websocket: WebSocket, user_id: str) -> None:
        super().disconnect(websocket, user_id)

    async def broadcast(self, message: dict, user_id: str) -> None:
        await super().broadcast(message, user_id)


manager = UserEventsManager()
