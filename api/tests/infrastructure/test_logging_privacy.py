import logging
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from hamcrest import assert_that, contains_string, empty, equal_to, is_, is_not

from app.api.conversation.chat_message_service import ChatMessageService
from app.api.conversation.conversation_service import ConversationService
from app.api.enterprise_settings.models import (
    DefaultLanguage,
    OrgSettingsResponse,
    PlanType,
)
from app.api.pii.repository import PII_TOKEN_MAP_COLLECTION_NAME, PiiVaultRepository
from app.api.pii.service import PiiService
from app.api.user.models import UserRole
from tests.audit.steps import mock_audit_service
from tests.pii.steps import mock_pii_service, mock_pii_vault_repository

# A string that appears nowhere else. If it turns up in a log record, message
# content leaked out of the request path.
SENTINEL = "zz-sentinel-my-iban-is-LT121000011101001000-zz"


def _logged_text(caplog) -> str:
    parts: list[str] = []
    for record in caplog.records:
        parts.append(record.getMessage())
        parts.append(repr(record.args))
        if record.exc_text:
            parts.append(record.exc_text)
    return " ".join(parts)


def _app_logged_text(caplog) -> str:
    parts: list[str] = []
    for record in caplog.records:
        if not record.name.startswith("app."):
            continue
        parts.append(record.getMessage())
        parts.append(repr(record.args))
    return " ".join(parts)


def _make_org_settings_service() -> MagicMock:
    service = MagicMock()
    service.get_by_enterprise_id = AsyncMock(
        return_value=OrgSettingsResponse(
            id="settings_1",
            enterprise_id="ent_1",
            title="Test Org",
            default_language=DefaultLanguage.ENGLISH,
        )
    )
    service.get_usage_summary = AsyncMock(
        return_value=MagicMock(plan_type=PlanType.TRIAL)
    )
    service.get_decrypted_openai_key = AsyncMock(return_value=None)
    service.add_usage_cost = AsyncMock()
    service.ensure_can_reply = AsyncMock(return_value=True)
    service.can_role_view_reference_docs = AsyncMock(return_value=True)
    service.can_role_view_reference_highlights = AsyncMock(return_value=True)
    return service


def _make_service() -> tuple[ChatMessageService, MagicMock]:
    message_repo = MagicMock()
    message_repo.create = AsyncMock(
        side_effect=lambda message: {**message, "id": "msg_1"}
    )
    message_repo.get_recent_for_context = AsyncMock(return_value=[])
    message_repo.count_by_conversation = AsyncMock(return_value=1)
    conversation_repo = MagicMock()
    conversation_repo.get_by_id = AsyncMock(
        return_value={
            "id": "conv_1",
            "enterprise_id": "ent_1",
            "user_id": "user_1",
            "status": "bot",
            "mode": "customer",
            "created_at": datetime.now(UTC),
            "updated_at": datetime.now(UTC),
        }
    )
    conversation_repo.update_last_user_message_at = AsyncMock()
    conversation_repo.update_title = AsyncMock()
    notification_service = MagicMock()
    notification_service.notify_user = AsyncMock()
    return (
        ChatMessageService(
            message_repo,
            conversation_repo,
            _make_org_settings_service(),
            notification_service,
            mock_pii_service(),
            mock_audit_service(),
        ),
        message_repo,
    )


class TestRequestPathLoggingContainsNoMessageContent:
    @pytest.mark.asyncio
    async def test_given_title_generation_fails_when_logging_then_omits_message_text(
        self, caplog
    ):
        # The regression this locks in: the title generator is called with the
        # user's first message, so logging the raw exception echoed a provider
        # error body containing that message straight into the logs.
        service, _ = _make_service()

        def _explode():
            raise RuntimeError(f"provider rejected prompt: {SENTINEL}")

        with (
            caplog.at_level(logging.DEBUG),
            patch(
                "app.api.conversation.chat_message_service.get_title_generator",
                side_effect=_explode,
            ),
        ):
            await service._generate_and_set_title("conv_1", SENTINEL)

        logged = _logged_text(caplog)
        assert_that(logged, contains_string("RuntimeError"))
        assert_that(SENTINEL in logged, is_(False))

    @pytest.mark.asyncio
    async def test_given_chain_init_fails_when_logging_then_omits_message_text(
        self, caplog
    ):
        service, _ = _make_service()

        def _explode(**kwargs):
            raise RuntimeError(f"model call failed for prompt: {SENTINEL}")

        with (
            caplog.at_level(logging.DEBUG),
            patch(
                "app.api.conversation.chat_message_service.manager.broadcast",
                new=AsyncMock(),
            ),
            patch(
                "app.api.conversation.chat_message_service.get_rag_chain",
                side_effect=_explode,
            ),
        ):
            async for _ in service.stream_assistant_response(
                "conv_1", "ent_1", SENTINEL, requester_role=UserRole.USER
            ):
                pass

        assert_that(SENTINEL in _logged_text(caplog), is_(False))

    @pytest.mark.asyncio
    async def test_given_successful_stream_when_logging_then_omits_message_text(
        self, caplog
    ):
        service, _ = _make_service()

        async def _astream(
            query,
            enterprise_id,
            chat_history,
            conversation_mode="customer",
            response_language=None,
        ):
            yield "Sure, "
            yield "here you go."

        rag_chain = MagicMock()
        rag_chain.astream = _astream
        rag_chain.determine_response_type = MagicMock(return_value="answered")
        rag_chain.sources = []

        token_counter = MagicMock()
        token_counter.calculate_total_tokens = MagicMock(return_value=50)
        token_counter.count_tokens = MagicMock(return_value=25)

        with (
            caplog.at_level(logging.DEBUG),
            patch(
                "app.api.conversation.chat_message_service.manager.broadcast",
                new=AsyncMock(),
            ),
            patch(
                "app.api.conversation.chat_message_service.get_rag_chain",
                return_value=rag_chain,
            ),
            patch(
                "app.api.conversation.chat_message_service.get_token_counter",
                return_value=token_counter,
            ),
        ):
            async for _ in service.stream_assistant_response(
                "conv_1", "ent_1", SENTINEL, requester_role=UserRole.USER
            ):
                pass

        assert_that(SENTINEL in _logged_text(caplog), is_(False))

    @pytest.mark.asyncio
    async def test_given_greeting_save_fails_when_logging_then_omits_greeting_text(
        self, caplog
    ):
        message_repo = MagicMock()
        message_repo.create = AsyncMock(
            side_effect=RuntimeError(f"duplicate key on document: {SENTINEL}")
        )
        message_repo.get_latest_by_conversations = AsyncMock(return_value={})
        conversation_repo = MagicMock()
        conversation_repo.create = AsyncMock(
            return_value={
                "id": "conv_1",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "status": "bot",
                "mode": "customer",
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        user_service = MagicMock()
        user_service.get_by_id = AsyncMock(return_value=None)
        notification_service = MagicMock()
        notification_service.notify_new_ticket = AsyncMock()
        service = ConversationService(
            conversation_repo,
            message_repo,
            user_service,
            notification_service,
            _make_org_settings_service(),
            mock_audit_service(),
            mock_pii_vault_repository(),
        )

        with (
            caplog.at_level(logging.DEBUG),
            patch(
                "app.api.conversation.conversation_service.enterprise_events_manager.broadcast",
                new=AsyncMock(),
            ),
        ):
            await service.create(user_id="user_1", enterprise_id="ent_1")

        logged = _logged_text(caplog)
        assert_that(SENTINEL in logged, is_(False))

    @pytest.mark.asyncio
    async def test_given_no_failures_when_streaming_then_no_record_holds_content(
        self, caplog
    ):
        service, message_repo = _make_service()

        async def _astream(
            query,
            enterprise_id,
            chat_history,
            conversation_mode="customer",
            response_language=None,
        ):
            yield "reply"

        rag_chain = MagicMock()
        rag_chain.astream = _astream
        rag_chain.determine_response_type = MagicMock(return_value="answered")
        rag_chain.sources = []
        token_counter = MagicMock()
        token_counter.calculate_total_tokens = MagicMock(return_value=1)
        token_counter.count_tokens = MagicMock(return_value=1)

        with (
            caplog.at_level(logging.DEBUG),
            patch(
                "app.api.conversation.chat_message_service.manager.broadcast",
                new=AsyncMock(),
            ),
            patch(
                "app.api.conversation.chat_message_service.get_rag_chain",
                return_value=rag_chain,
            ),
            patch(
                "app.api.conversation.chat_message_service.get_token_counter",
                return_value=token_counter,
            ),
        ):
            async for _ in service.stream_assistant_response(
                "conv_1", "ent_1", SENTINEL, requester_role=UserRole.USER
            ):
                pass

        # The message really was persisted -- the assertion above is about logs,
        # not about the flow quietly doing nothing.
        persisted = [
            call.args[0]["content"] for call in message_repo.create.await_args_list
        ]
        assert_that(persisted, is_not(empty()))
        assert_that(SENTINEL in " ".join(persisted), is_(True))
        assert_that(SENTINEL in _logged_text(caplog), is_(False))


class TestPiiVaultDoesNotLeakToLogs:
    @pytest.mark.asyncio
    async def test_given_masking_a_message_when_logging_then_no_value_or_mapping(
        self, test_db, caplog
    ):
        # The vault holds the only decryptable copy of what was masked. A stray
        # log line carrying a mapping would hand back exactly what masking took
        # away.
        service = PiiService(PiiVaultRepository(test_db))

        with caplog.at_level(logging.DEBUG):
            masked, mapping = await service.mask(
                SENTINEL, conversation_id="conv_1", enterprise_id="ent_1"
            )
            await service.unmask(masked, conversation_id="conv_1")

        assert_that(masked, is_not(contains_string("LT121000011101001000")))
        logged = _logged_text(caplog)
        assert_that(SENTINEL in logged, is_(False))
        assert_that("LT121000011101001000" in logged, is_(False))

    @pytest.mark.asyncio
    async def test_given_undecryptable_vault_row_when_loading_then_type_only_logged(
        self, test_db, caplog
    ):
        service = PiiService(PiiVaultRepository(test_db))
        await test_db[PII_TOKEN_MAP_COLLECTION_NAME].insert_one(
            {
                "conversation_id": "conv_1",
                "enterprise_id": "ent_1",
                "token": "{Email_1}",
                "entity_type": "email",
                "value_ciphertext": "not-a-fernet-token",
                "value_hash": "deadbeef",
                "created_at": datetime.now(UTC),
            }
        )

        with caplog.at_level(logging.DEBUG):
            mapping = await service.load_mapping("conv_1")

        # Application logs only. The driver echoes whole documents at DEBUG, so
        # asserting over every logger here would be a test of pymongo rather
        # than of this code path.
        assert_that(len(mapping), equal_to(0))
        assert_that("not-a-fernet-token" in _app_logged_text(caplog), is_(False))
        assert_that("InvalidToken" in _app_logged_text(caplog), is_(True))
