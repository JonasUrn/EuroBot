from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from hamcrest import assert_that, equal_to
from starlette.websockets import WebSocketDisconnect

from app.api.conversation.router import organization_websocket_endpoint
from app.api.user.models import UserRole


class _FakeWebSocket:
    def __init__(self, auth_payload: dict):
        self._auth_payload = auth_payload
        self.accepted = False
        self.closed_code = None
        self.closed_reason = None
        self.sent_json_messages: list[dict] = []

    async def accept(self) -> None:
        self.accepted = True

    async def receive_json(self) -> dict:
        return self._auth_payload

    async def close(self, code: int, reason: str) -> None:
        self.closed_code = code
        self.closed_reason = reason

    async def send_json(self, payload: dict) -> None:
        self.sent_json_messages.append(payload)

    async def receive_text(self) -> str:
        raise RuntimeError("disconnect")


class _DisconnectingWebSocket(_FakeWebSocket):
    async def receive_json(self) -> dict:
        raise WebSocketDisconnect(code=1006)


class _DisconnectAfterConnectWebSocket(_FakeWebSocket):
    async def receive_text(self) -> str:
        raise WebSocketDisconnect(code=1006)


class TestOrganizationWebSocketEndpoint:
    @pytest.mark.asyncio
    async def test_given_missing_token_when_connecting_then_closes_with_4008(self):
        websocket = _FakeWebSocket(auth_payload={})
        auth_service = MagicMock()
        user_service = MagicMock()

        await organization_websocket_endpoint(websocket, auth_service, user_service)

        assert_that(websocket.accepted, equal_to(True))
        assert_that(websocket.closed_code, equal_to(4008))
        assert_that(
            websocket.closed_reason,
            equal_to("Authentication token required"),
        )

    @pytest.mark.asyncio
    async def test_given_disconnect_during_auth_when_connecting_then_returns_cleanly(
        self,
    ):
        websocket = _DisconnectingWebSocket(auth_payload={})
        auth_service = MagicMock()
        user_service = MagicMock()

        await organization_websocket_endpoint(websocket, auth_service, user_service)

        assert_that(websocket.closed_code, equal_to(None))
        assert_that(websocket.closed_reason, equal_to(None))

    @pytest.mark.asyncio
    async def test_given_invalid_token_when_connecting_then_closes_with_4008(self):
        websocket = _FakeWebSocket(auth_payload={"token": "bad-token"})
        auth_service = MagicMock()
        auth_service.decode_token.side_effect = HTTPException(
            status_code=401, detail="Invalid token"
        )
        user_service = MagicMock()

        await organization_websocket_endpoint(websocket, auth_service, user_service)

        assert_that(websocket.closed_code, equal_to(4008))
        assert_that(websocket.closed_reason, equal_to("Invalid authentication token"))

    @pytest.mark.asyncio
    async def test_given_expired_token_when_connecting_then_closes_with_4008(self):
        websocket = _FakeWebSocket(auth_payload={"token": "expired-token"})
        auth_service = MagicMock()
        auth_service.decode_token.side_effect = HTTPException(
            status_code=401, detail="Token expired"
        )
        user_service = MagicMock()

        await organization_websocket_endpoint(websocket, auth_service, user_service)

        assert_that(websocket.closed_code, equal_to(4008))
        assert_that(websocket.closed_reason, equal_to("Token has expired"))

    @pytest.mark.asyncio
    async def test_given_user_role_when_connecting_then_closes_with_4003(self):
        websocket = _FakeWebSocket(auth_payload={"token": "valid-token"})
        auth_service = MagicMock()
        auth_service.decode_token.return_value = MagicMock(sub="user_1")
        user_service = MagicMock()
        user_service.get_by_id = AsyncMock(
            return_value=MagicMock(role=UserRole.USER, enterprise_id="ent_1")
        )

        await organization_websocket_endpoint(websocket, auth_service, user_service)

        assert_that(websocket.closed_code, equal_to(4003))
        assert_that(websocket.closed_reason, equal_to("Insufficient permissions"))

    @pytest.mark.asyncio
    async def test_given_valid_employee_when_connecting_then_registers_and_disconnects(
        self,
    ):
        websocket = _FakeWebSocket(auth_payload={"token": "valid-token"})
        auth_service = MagicMock()
        auth_service.decode_token.return_value = MagicMock(sub="emp_1")
        user_service = MagicMock()
        user_service.get_by_id = AsyncMock(
            return_value=MagicMock(role=UserRole.EMPLOYEE, enterprise_id="ent_1")
        )

        with (
            patch(
                "app.api.conversation.router.enterprise_events_manager.connect"
            ) as mock_connect,
            patch(
                "app.api.conversation.router.enterprise_events_manager.disconnect"
            ) as mock_disconnect,
        ):
            await organization_websocket_endpoint(websocket, auth_service, user_service)

        assert_that(websocket.sent_json_messages[0]["type"], equal_to("connected"))
        mock_connect.assert_called_once_with(websocket, "ent_1")
        mock_disconnect.assert_called_once_with(websocket, "ent_1")

    @pytest.mark.asyncio
    async def test_given_valid_employee_disconnects_after_connect_then_unregisters(
        self,
    ):
        websocket = _DisconnectAfterConnectWebSocket(
            auth_payload={"token": "valid-token"}
        )
        auth_service = MagicMock()
        auth_service.decode_token.return_value = MagicMock(sub="emp_1")
        user_service = MagicMock()
        user_service.get_by_id = AsyncMock(
            return_value=MagicMock(role=UserRole.EMPLOYEE, enterprise_id="ent_1")
        )

        with (
            patch(
                "app.api.conversation.router.enterprise_events_manager.connect"
            ) as mock_connect,
            patch(
                "app.api.conversation.router.enterprise_events_manager.disconnect"
            ) as mock_disconnect,
        ):
            await organization_websocket_endpoint(websocket, auth_service, user_service)

        mock_connect.assert_called_once_with(websocket, "ent_1")
        mock_disconnect.assert_called_once_with(websocket, "ent_1")
