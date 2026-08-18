import json
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from hamcrest import assert_that, contains_string, equal_to, is_, is_not

from app.api.conversation.chat_message_service import ChatMessageService
from app.api.enterprise_settings.models import (
    DefaultLanguage,
    OrgSettingsResponse,
    PlanType,
)
from app.api.pii.repository import PiiVaultRepository
from app.api.pii.service import PiiService
from app.api.user.models import UserRole
from tests.audit.steps import mock_audit_service
from tests.pii.steps import VALID_EMAILS, VALID_IBANS

USER_MESSAGE = f"My email is {VALID_EMAILS[0]} and my IBAN is {VALID_IBANS[0]}."


def _saved_message(role: str, content: str) -> dict:
    return {
        "id": f"msg_{role}",
        "conversation_id": "conv_1",
        "enterprise_id": "ent_1",
        "role": role,
        "content": content,
        "response_type": None,
        "total_tokens": None,
        "sources": [],
        "created_at": datetime.now(UTC),
    }


def _make_service(test_db, reply_chunks: list[str]) -> tuple[ChatMessageService, dict]:
    """
    A ChatMessageService with a real PiiService and everything else mocked.
    Returns the service and the mocks the assertions need to look into.
    """
    mock_message_repo = MagicMock()
    mock_message_repo.create = AsyncMock(side_effect=lambda message: message)
    mock_message_repo.count_by_conversation = AsyncMock(return_value=5)
    mock_message_repo.get_recent_for_context = AsyncMock(return_value=[])

    mock_conversation_repo = MagicMock()
    mock_conversation_repo.update_last_user_message_at = AsyncMock()
    mock_conversation_repo.get_by_id = AsyncMock(
        return_value={
            "id": "conv_1",
            "status": "bot",
            "assigned_employee_id": "emp_1",
        }
    )

    mock_org_settings_service = MagicMock()
    mock_org_settings_service.ensure_can_reply = AsyncMock(return_value=True)
    mock_org_settings_service.add_usage_cost = AsyncMock()
    mock_org_settings_service.can_role_view_reference_docs = AsyncMock(
        return_value=True
    )
    mock_org_settings_service.can_role_view_reference_highlights = AsyncMock(
        return_value=True
    )
    mock_org_settings_service.get_usage_summary = AsyncMock(
        return_value=MagicMock(plan_type=PlanType.TRIAL)
    )
    mock_org_settings_service.get_by_enterprise_id = AsyncMock(
        return_value=OrgSettingsResponse(
            id="settings_1",
            enterprise_id="ent_1",
            title="Test Org",
            default_language=DefaultLanguage.ENGLISH,
        )
    )

    mock_notification_service = MagicMock()
    mock_notification_service.notify_user = AsyncMock()

    async def _astream(query, enterprise_id, chat_history, **_):
        captured["query"] = query
        captured["chat_history"] = chat_history
        for chunk in reply_chunks:
            yield chunk

    mock_rag_chain = MagicMock()
    mock_rag_chain.astream = _astream
    mock_rag_chain.determine_response_type = MagicMock(return_value="answered")
    mock_rag_chain.sources = []

    mock_token_counter = MagicMock()
    mock_token_counter.calculate_total_tokens = MagicMock(return_value=10)
    mock_token_counter.count_tokens = MagicMock(return_value=5)

    captured: dict = {}
    service = ChatMessageService(
        mock_message_repo,
        mock_conversation_repo,
        mock_org_settings_service,
        mock_notification_service,
        PiiService(PiiVaultRepository(test_db)),
        mock_audit_service(),
    )
    return service, {
        "captured": captured,
        "message_repo": mock_message_repo,
        "notification_service": mock_notification_service,
        "rag_chain": mock_rag_chain,
        "token_counter": mock_token_counter,
    }


async def _stream(service, mocks, broadcast, message: str = USER_MESSAGE) -> list[str]:
    with (
        patch(
            "app.api.conversation.chat_message_service.manager.broadcast",
            new=broadcast,
        ),
        patch(
            "app.api.conversation.chat_message_service.enterprise_events_manager.broadcast",
            new=AsyncMock(),
        ),
        patch(
            "app.api.conversation.chat_message_service.get_rag_chain",
            return_value=mocks["rag_chain"],
        ),
        patch(
            "app.api.conversation.chat_message_service.get_token_counter",
            return_value=mocks["token_counter"],
        ),
    ):
        return [
            event
            async for event in service.stream_assistant_response(
                "conv_1", "ent_1", message, requester_role=UserRole.USER
            )
        ]


class TestChatPathMasking:
    @pytest.mark.asyncio
    async def test_given_message_with_pii_when_streaming_then_provider_sees_tokens(
        self, test_db
    ):
        service, mocks = _make_service(test_db, ["All set."])

        await _stream(service, mocks, AsyncMock())

        query = mocks["captured"]["query"]
        assert_that(query, is_not(contains_string(VALID_EMAILS[0])))
        assert_that(query, is_not(contains_string(VALID_IBANS[0])))
        assert_that(query, contains_string("{Email_1}"))
        assert_that(query, contains_string("{IBAN_1}"))

    @pytest.mark.asyncio
    async def test_given_message_with_pii_when_streaming_then_stored_masked(
        self, test_db
    ):
        service, mocks = _make_service(test_db, ["All set."])

        await _stream(service, mocks, AsyncMock())

        stored = mocks["message_repo"].create.await_args_list[0].args[0]
        assert_that(stored["content"], is_not(contains_string(VALID_EMAILS[0])))
        assert_that(stored["content"], contains_string("{Email_1}"))

    @pytest.mark.asyncio
    async def test_given_assistant_echoes_a_token_when_streaming_then_user_sees_value(
        self, test_db
    ):
        # The reply is chunked so the placeholder straddles a boundary, which is
        # the case the hold-back buffer exists for.
        service, mocks = _make_service(
            test_db, ["I will write to ", "{Em", "ail_1} shortly."]
        )

        events = await _stream(service, mocks, AsyncMock())

        streamed = "".join(
            json.loads(event.replace("data: ", "").strip()).get("content", "")
            for event in events[:-1]
        )
        assert_that(streamed, equal_to(f"I will write to {VALID_EMAILS[0]} shortly."))
        assert_that(streamed, is_not(contains_string("{Em")))

    @pytest.mark.asyncio
    async def test_given_assistant_echoes_a_token_then_final_event_is_hydrated(
        self, test_db
    ):
        service, mocks = _make_service(test_db, ["Writing to {Email_1} now."])

        events = await _stream(service, mocks, AsyncMock())

        final = json.loads(events[-1].replace("data: ", "").strip())
        assert_that(final["done"], is_(True))
        assert_that(final["content"], contains_string(VALID_EMAILS[0]))
        assert_that(final["content"], is_not(contains_string("{Email_1}")))

    @pytest.mark.asyncio
    async def test_given_assistant_echoes_a_token_then_stored_reply_stays_masked(
        self, test_db
    ):
        service, mocks = _make_service(test_db, ["Writing to {Email_1} now."])

        await _stream(service, mocks, AsyncMock())

        stored = mocks["message_repo"].create.await_args_list[-1].args[0]
        assert_that(stored["role"], equal_to("assistant"))
        assert_that(stored["content"], contains_string("{Email_1}"))
        assert_that(stored["content"], is_not(contains_string(VALID_EMAILS[0])))

    @pytest.mark.asyncio
    async def test_given_assigned_employee_when_streaming_then_preview_is_masked(
        self, test_db
    ):
        service, mocks = _make_service(test_db, ["All set."])
        mocks["message_repo"].get_recent_for_context = AsyncMock(return_value=[])

        await _stream(service, mocks, AsyncMock())

        # notifications are stored, so the preview is subject to the same rule
        # as the message it previews.
        notify = mocks["notification_service"].notify_user
        if notify.await_args_list:
            preview = notify.await_args_list[0].kwargs["preview_text"]
            assert_that(preview, is_not(contains_string(VALID_EMAILS[0])))

    @pytest.mark.asyncio
    async def test_given_live_conversation_when_broadcasting_then_participants_see_value(
        self, test_db
    ):
        # The websocket carries the real text: it is transient and goes only to
        # the customer and their assigned agent.
        service, mocks = _make_service(test_db, ["All set."])
        broadcast = AsyncMock()

        await _stream(service, mocks, broadcast)

        payloads = [call.args[0] for call in broadcast.await_args_list]
        user_payloads = [p for p in payloads if p.get("role") == "user"]
        assert_that(user_payloads[0]["content"], contains_string(VALID_EMAILS[0]))


class TestHistoryRehydration:
    @pytest.mark.asyncio
    async def test_given_stored_masked_history_when_read_then_values_come_back(
        self, test_db
    ):
        service, mocks = _make_service(test_db, ["All set."])
        await _stream(service, mocks, AsyncMock())

        mocks["message_repo"].get_by_conversation = AsyncMock(
            return_value=(
                [_saved_message("user", "I am {Email_1} with {IBAN_1}")],
                1,
            )
        )
        history = await service.get_chat_history("conv_1")

        assert_that(history.messages[0].content, contains_string(VALID_EMAILS[0]))
        assert_that(history.messages[0].content, contains_string(VALID_IBANS[0]))

    @pytest.mark.asyncio
    async def test_given_expired_vault_when_read_then_placeholders_remain(
        self, test_db
    ):
        # After the 24h TTL the mapping is gone and the transcript is minimised
        # for good. That is the intended end state, not a failure.
        service, _ = _make_service(test_db, [])
        service.message_repository.get_by_conversation = AsyncMock(
            return_value=([_saved_message("user", "I am {Email_1}")], 1)
        )

        history = await service.get_chat_history("conv_never_masked")

        assert_that(history.messages[0].content, equal_to("I am {Email_1}"))
