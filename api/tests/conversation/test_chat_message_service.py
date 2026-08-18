import json
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from hamcrest import (
    assert_that,
    contains_string,
    equal_to,
    greater_than,
    has_length,
    is_,
)

from app.api.conversation.chat_message_models import (
    AnswerType,
    AssistantResponseType,
    MessageRole,
    SourceReference,
)
from app.api.conversation.chat_message_service import ChatMessageService
from app.api.conversation.conversation_models import ConversationStatus
from app.api.enterprise_settings.models import (
    OrgSettingsResponse,
    PlanType,
)
from app.api.user.models import UserRole
from app.config import config
from tests.audit.steps import mock_audit_service
from tests.pii.steps import VALID_EMAILS, mock_pii_service


class TestChatMessageService:
    @pytest.mark.asyncio
    async def test_given_assistant_message_when_saving_then_persists_model_provenance(
        self,
    ):
        message_repo = MagicMock()
        message_repo.create = AsyncMock(side_effect=lambda message: message)
        service = ChatMessageService(
            message_repo,
            MagicMock(),
            MagicMock(),
            MagicMock(),
            mock_pii_service(),
            mock_audit_service(),
        )

        saved = await service._save_message(
            conversation_id="conv_1",
            enterprise_id="ent_1",
            role=MessageRole.ASSISTANT,
            content="Generated response",
        )

        assert_that(saved["model_provider"], equal_to(config["model_provider"]))
        assert_that(saved["model_name"], equal_to(config["model_name"]))

    @pytest.mark.asyncio
    async def test_given_lithuanian_default_language_when_resolving_response_language_then_uses_default(
        self,
    ):
        mock_org_settings_service = MagicMock()
        mock_org_settings_service.get_by_enterprise_id = AsyncMock(
            return_value=OrgSettingsResponse(
                id="settings_1",
                enterprise_id="ent_1",
                title="Test Org",
                default_language="lt",
            )
        )
        service = ChatMessageService(
            MagicMock(),
            MagicMock(),
            mock_org_settings_service,
            MagicMock(),
            mock_pii_service(),
            mock_audit_service(),
        )

        result = await service._response_language_for("ent_1", "What did I ask before?")

        assert_that(result, equal_to("lt"))

    @pytest.mark.asyncio
    async def test_given_explicit_english_request_when_resolving_response_language_then_uses_english(
        self,
    ):
        mock_org_settings_service = MagicMock()
        mock_org_settings_service.get_by_enterprise_id = AsyncMock(
            return_value=OrgSettingsResponse(
                id="settings_1",
                enterprise_id="ent_1",
                title="Test Org",
                default_language="lt",
            )
        )
        service = ChatMessageService(
            MagicMock(),
            MagicMock(),
            mock_org_settings_service,
            MagicMock(),
            mock_pii_service(),
            mock_audit_service(),
        )

        result = await service._response_language_for(
            "ent_1", "Please answer in English."
        )

        assert_that(result, equal_to("en"))

    @pytest.mark.asyncio
    async def test_given_conversation_language_when_resolving_then_outranks_org_default(
        self,
    ):
        mock_org_settings_service = MagicMock()
        mock_org_settings_service.get_by_enterprise_id = AsyncMock(
            return_value=OrgSettingsResponse(
                id="settings_1",
                enterprise_id="ent_1",
                title="Test Org",
                default_language="en",
                enabled_languages=["en", "lt"],
            )
        )
        service = ChatMessageService(
            MagicMock(),
            MagicMock(),
            mock_org_settings_service,
            MagicMock(),
            mock_pii_service(),
            mock_audit_service(),
        )

        result = await service._response_language_for(
            "ent_1", "What are your hours?", conversation={"language": "lt"}
        )

        assert_that(result, equal_to("lt"))

    @pytest.mark.asyncio
    async def test_given_conversation_language_then_outranks_in_message_detection(
        self,
    ):
        """A visitor who picked Lithuanian should not be flipped back to
        English because they pasted an English error message."""
        service = ChatMessageService(
            MagicMock(),
            MagicMock(),
            MagicMock(),
            MagicMock(),
            mock_pii_service(),
            mock_audit_service(),
        )

        result = await service._response_language_for(
            "ent_1",
            "Please answer in English.",
            conversation={"language": "lt"},
        )

        assert_that(result, equal_to("lt"))

    @pytest.mark.asyncio
    async def test_given_legacy_conversation_language_then_normalized(self):
        service = ChatMessageService(
            MagicMock(),
            MagicMock(),
            MagicMock(),
            MagicMock(),
            mock_pii_service(),
            mock_audit_service(),
        )

        result = await service._response_language_for(
            "ent_1", "hello", conversation={"language": "lithuanian"}
        )

        assert_that(result, equal_to("lt"))

    @pytest.mark.asyncio
    async def test_given_settings_unavailable_then_falls_back_to_text_detection(self):
        """Last resort in the resolution order, reached only when the org
        settings cannot be loaded at all."""
        mock_org_settings_service = MagicMock()
        mock_org_settings_service.get_by_enterprise_id = AsyncMock(
            side_effect=RuntimeError("settings unavailable")
        )
        service = ChatMessageService(
            MagicMock(),
            MagicMock(),
            mock_org_settings_service,
            MagicMock(),
            mock_pii_service(),
            mock_audit_service(),
        )

        result = await service._response_language_for(
            "ent_1", "Sveiki, ar galite padėti?"
        )

        assert_that(result, equal_to("lt"))

    def test_given_lithuanian_handoff_message_then_uses_customer_service_specialist_role(
        self,
    ):
        service = ChatMessageService(
            MagicMock(),
            MagicMock(),
            MagicMock(),
            MagicMock(),
            mock_pii_service(),
            mock_audit_service(),
        )

        result = service._handoff_message_for("lt")

        assert_that(result, contains_string("klientų aptarnavimo specialistu"))
        assert_that("pagalbos specialist" in result, is_(False))

    @pytest.mark.asyncio
    async def test_given_conversation_when_get_history_then_returns_paginated_response(
        self,
    ):
        mock_message_repo = MagicMock()
        mock_message_repo.get_by_conversation = AsyncMock(
            return_value=(
                [
                    {
                        "id": "msg_1",
                        "conversation_id": "conv_1",
                        "enterprise_id": "ent_1",
                        "role": "user",
                        "content": "Hello",
                        "response_type": None,
                        "total_tokens": None,
                        "created_at": datetime.now(UTC),
                    }
                ],
                1,
            )
        )
        mock_conversation_repo = MagicMock()
        mock_org_settings_service = MagicMock()
        mock_notification_service = MagicMock()
        mock_notification_service.notify_user = AsyncMock()
        service = ChatMessageService(
            mock_message_repo,
            mock_conversation_repo,
            mock_org_settings_service,
            mock_notification_service,
            mock_pii_service(),
            mock_audit_service(),
        )

        result = await service.get_chat_history("conv_1", page=1, page_size=50)

        assert_that(result.messages, has_length(1))
        assert_that(result.total, equal_to(1))

    @pytest.mark.asyncio
    async def test_given_employee_message_when_sending_then_saves_with_employee_role(
        self,
    ):
        mock_message_repo = MagicMock()
        mock_message_repo.create = AsyncMock(
            return_value={
                "id": "msg_1",
                "conversation_id": "conv_1",
                "enterprise_id": "ent_1",
                "role": "employee",
                "content": "I can help",
                "response_type": None,
                "total_tokens": None,
                "sources": [],
                "created_at": datetime.now(UTC),
            }
        )
        mock_conversation_repo = MagicMock()
        mock_conversation_repo.get_by_id = AsyncMock(
            return_value={"id": "conv_1", "status": "bot"}
        )
        mock_conversation_repo.update = AsyncMock(return_value={})
        mock_org_settings_service = MagicMock()
        mock_notification_service = MagicMock()
        mock_notification_service.notify_user = AsyncMock()
        service = ChatMessageService(
            mock_message_repo,
            mock_conversation_repo,
            mock_org_settings_service,
            mock_notification_service,
            mock_pii_service(),
            mock_audit_service(),
        )

        result = await service.send_employee_message("conv_1", "ent_1", "I can help")

        assert_that(result.role, equal_to(MessageRole.EMPLOYEE))

    @pytest.mark.asyncio
    async def test_given_assistant_message_when_response_has_no_data_indicator_then_type_is_not_answered(
        self,
    ):
        mock_message_repo = MagicMock()
        mock_message_repo.create = AsyncMock(
            return_value={
                "id": "msg_1",
                "conversation_id": "conv_1",
                "enterprise_id": "ent_1",
                "role": "assistant",
                "content": "I don't have the relevant data",
                "response_type": "not_answered",
                "total_tokens": 50,
                "sources": [],
                "created_at": datetime.now(UTC),
            }
        )
        mock_conversation_repo = MagicMock()
        mock_org_settings_service = MagicMock()
        mock_notification_service = MagicMock()
        mock_notification_service.notify_user = AsyncMock()
        service = ChatMessageService(
            mock_message_repo,
            mock_conversation_repo,
            mock_org_settings_service,
            mock_notification_service,
            mock_pii_service(),
            mock_audit_service(),
        )

        result = service._to_response(
            {
                "id": "msg_1",
                "conversation_id": "conv_1",
                "enterprise_id": "ent_1",
                "role": "assistant",
                "content": "I don't have the relevant data",
                "response_type": "not_answered",
                "total_tokens": 50,
                "sources": [],
                "created_at": datetime.now(UTC),
            }
        )

        assert_that(result.response_type, equal_to(AssistantResponseType.NOT_ANSWERED))
        assert_that(result.answer_type, equal_to(AnswerType.HANDOFF_PROPOSAL))

    @pytest.mark.asyncio
    async def test_given_user_message_save_fails_when_streaming_then_yields_error_and_stops(
        self,
    ):
        mock_message_repo = MagicMock()
        mock_message_repo.create = AsyncMock(side_effect=Exception("DB write failed"))
        mock_conversation_repo = MagicMock()
        mock_org_settings_service = MagicMock()
        mock_notification_service = MagicMock()
        mock_notification_service.notify_user = AsyncMock()
        service = ChatMessageService(
            mock_message_repo,
            mock_conversation_repo,
            mock_org_settings_service,
            mock_notification_service,
            mock_pii_service(),
            mock_audit_service(),
        )

        events = []
        async for event in service.stream_assistant_response(
            "conv_1", "ent_1", "hello", requester_role=UserRole.USER
        ):
            events.append(event)

        assert_that(events, has_length(1))
        payload = json.loads(events[0])
        assert_that(payload["done"], is_(True))
        assert_that("error" in payload, is_(True))

    @pytest.mark.asyncio
    async def test_given_timestamp_update_fails_when_streaming_then_continues_and_yields_response(
        self,
    ):
        saved_user_msg = {
            "id": "msg_1",
            "conversation_id": "conv_1",
            "enterprise_id": "ent_1",
            "role": "user",
            "content": "help me",
            "response_type": None,
            "total_tokens": None,
            "created_at": datetime.now(UTC),
        }
        saved_assistant_msg = {**saved_user_msg, "id": "msg_2", "role": "assistant"}

        mock_message_repo = MagicMock()
        mock_message_repo.create = AsyncMock(
            side_effect=[saved_user_msg, saved_assistant_msg]
        )
        mock_message_repo.count_by_conversation = AsyncMock(return_value=5)
        mock_message_repo.get_recent_for_context = AsyncMock(return_value=[])

        mock_conversation_repo = MagicMock()
        mock_conversation_repo.update_last_user_message_at = AsyncMock(
            side_effect=Exception("timestamp update failed")
        )
        mock_conversation_repo.get_by_id = AsyncMock(
            return_value={"id": "conv_1", "status": "bot"}
        )

        mock_usage = MagicMock()
        mock_usage.plan_type = PlanType.TRIAL
        mock_org_settings_service = MagicMock()
        mock_org_settings_service.ensure_can_reply = AsyncMock(return_value=True)
        mock_org_settings_service.get_usage_summary = AsyncMock(return_value=mock_usage)
        mock_org_settings_service.get_by_enterprise_id = AsyncMock(
            return_value=OrgSettingsResponse(
                id="settings_1",
                enterprise_id="ent_1",
                title="Test Org",
                default_language="lt",
            )
        )
        mock_org_settings_service.add_usage_cost = AsyncMock()
        mock_org_settings_service.can_role_view_reference_docs = AsyncMock(
            return_value=True
        )
        mock_org_settings_service.can_role_view_reference_highlights = AsyncMock(
            return_value=True
        )

        async def _mock_astream(
            query,
            enterprise_id,
            chat_history,
            conversation_mode="customer",
            response_language=None,
        ):
            _ = conversation_mode
            yield "Shipping to the repair center "
            yield "is free."

        mock_rag_chain = MagicMock()
        mock_rag_chain.astream = _mock_astream
        mock_rag_chain.determine_response_type = MagicMock(return_value="answered")
        mock_rag_chain.sources = [
            SourceReference(
                document_id="doc-1",
                filename="terms.txt",
                snippet="Shipping to the repair center is free for approved warranty claims.",
            ),
            SourceReference(
                document_id="doc-2",
                filename="faq.pdf",
                snippet="Another cited passage.",
            ),
        ]

        mock_token_counter = MagicMock()
        mock_token_counter.calculate_total_tokens = MagicMock(return_value=50)
        mock_token_counter.count_tokens = MagicMock(return_value=25)

        with (
            patch(
                "app.api.conversation.chat_message_service.manager.broadcast",
                new=AsyncMock(),
            ),
            patch(
                "app.api.conversation.chat_message_service.get_rag_chain",
                return_value=mock_rag_chain,
            ),
            patch(
                "app.api.conversation.chat_message_service.get_token_counter",
                return_value=mock_token_counter,
            ),
        ):
            mock_notification_service = MagicMock()
            mock_notification_service.notify_user = AsyncMock()
            service = ChatMessageService(
                mock_message_repo,
                mock_conversation_repo,
                mock_org_settings_service,
                mock_notification_service,
                mock_pii_service(),
                mock_audit_service(),
            )

            events = []
            async for event in service.stream_assistant_response(
                "conv_1", "ent_1", "help me", requester_role=UserRole.USER
            ):
                events.append(event)

        # Should have chunk events plus a final done event
        assert_that(len(events), greater_than(1))
        final_payload = json.loads(events[-1].replace("data: ", "").strip())
        assert_that(final_payload["done"], is_(True))
        assert_that("error" not in final_payload, is_(True))
        assert_that(final_payload["sources"], has_length(1))

        saved_message = mock_message_repo.create.await_args_list[-1].args[0]
        assert_that(
            saved_message["content"],
            contains_string("Shipping to the repair center is free."),
        )
        assert_that(
            saved_message["content"],
            contains_string(
                "[Shipping to the repair center is free.](#source?documentId=doc-1"
            ),
        )
        assert_that("(terms.txt)](#source?" in saved_message["content"], is_(False))
        assert_that(saved_message["sources"], has_length(1))

    @pytest.mark.asyncio
    async def test_given_recent_conversation_messages_when_streaming_then_passes_history_to_chain(
        self,
    ):
        saved_user_msg = {
            "id": "msg_3",
            "conversation_id": "conv_1",
            "enterprise_id": "ent_1",
            "role": "user",
            "content": "As per latest message, what should I do?",
            "response_type": None,
            "total_tokens": None,
            "sources": [],
            "created_at": datetime.now(UTC),
        }
        saved_assistant_msg = {
            **saved_user_msg,
            "id": "msg_4",
            "role": "assistant",
            "content": "Use the return label from your account.",
        }
        recent_history = [
            {
                "role": "user",
                "content": "My latest message says the laptop battery is swelling.",
            },
            {
                "role": "assistant",
                "content": "Stop using the laptop and request a repair label.",
            },
            {
                "role": "user",
                "content": "As per latest message, what should I do?",
            },
        ]

        mock_message_repo = MagicMock()
        mock_message_repo.create = AsyncMock(
            side_effect=[saved_user_msg, saved_assistant_msg]
        )
        mock_message_repo.count_by_conversation = AsyncMock(return_value=5)
        mock_message_repo.get_recent_for_context = AsyncMock(
            return_value=recent_history
        )

        mock_conversation_repo = MagicMock()
        mock_conversation_repo.update_last_user_message_at = AsyncMock()
        mock_conversation_repo.get_by_id = AsyncMock(
            return_value={"id": "conv_1", "status": ConversationStatus.BOT.value}
        )

        mock_usage = MagicMock()
        mock_usage.plan_type = PlanType.TRIAL
        mock_org_settings_service = MagicMock()
        mock_org_settings_service.ensure_can_reply = AsyncMock(return_value=True)
        mock_org_settings_service.get_usage_summary = AsyncMock(return_value=mock_usage)
        mock_org_settings_service.get_by_enterprise_id = AsyncMock(
            return_value=OrgSettingsResponse(
                id="settings_1",
                enterprise_id="ent_1",
                title="Test Org",
                default_language="lt",
            )
        )
        mock_org_settings_service.add_usage_cost = AsyncMock()
        mock_org_settings_service.can_role_view_reference_docs = AsyncMock(
            return_value=True
        )
        mock_org_settings_service.can_role_view_reference_highlights = AsyncMock(
            return_value=True
        )

        captured_history = None
        captured_response_language = None
        captured_enterprise_id = None

        async def _mock_astream(
            query,
            enterprise_id,
            chat_history,
            conversation_mode="customer",
            response_language=None,
        ):
            nonlocal captured_history, captured_response_language
            nonlocal captured_enterprise_id
            _ = query, conversation_mode
            captured_enterprise_id = enterprise_id
            captured_history = chat_history
            captured_response_language = response_language
            yield "Use the return label from your account."

        mock_rag_chain = MagicMock()
        mock_rag_chain.astream = _mock_astream
        mock_rag_chain.determine_response_type = MagicMock(return_value="answered")
        mock_rag_chain.sources = []

        mock_token_counter = MagicMock()
        mock_token_counter.calculate_total_tokens = MagicMock(return_value=50)
        mock_token_counter.count_tokens = MagicMock(return_value=25)

        with (
            patch(
                "app.api.conversation.chat_message_service.manager.broadcast",
                new=AsyncMock(),
            ),
            patch(
                "app.api.conversation.chat_message_service.get_rag_chain",
                return_value=mock_rag_chain,
            ) as mock_get_rag_chain,
            patch(
                "app.api.conversation.chat_message_service.get_token_counter",
                return_value=mock_token_counter,
            ),
        ):
            service = ChatMessageService(
                mock_message_repo,
                mock_conversation_repo,
                mock_org_settings_service,
                MagicMock(),
                mock_pii_service(),
                mock_audit_service(),
            )

            events = []
            async for event in service.stream_assistant_response(
                "conv_1",
                "ent_1",
                "As per latest message, what should I do?",
                requester_role=UserRole.USER,
            ):
                events.append(event)

        mock_message_repo.get_recent_for_context.assert_awaited_once_with("conv_1")
        assert_that(captured_history, equal_to(recent_history))
        assert_that(captured_response_language, equal_to("lt"))
        assert_that(events, has_length(2))
        # The conversation's tenant must reach both the chain construction and
        # the retrieval call - it is what scopes the vector search.
        assert_that(
            mock_get_rag_chain.call_args.kwargs["enterprise_id"], equal_to("ent_1")
        )
        assert_that(captured_enterprise_id, equal_to("ent_1"))

    @pytest.mark.asyncio
    async def test_given_open_support_conversation_when_streaming_then_skips_ai_reply(
        self,
    ):
        saved_user_msg = {
            "id": "msg_1",
            "conversation_id": "conv_1",
            "enterprise_id": "ent_1",
            "role": "user",
            "content": "Are you there?",
            "response_type": None,
            "total_tokens": None,
            "sources": [],
            "created_at": datetime.now(UTC),
        }

        mock_message_repo = MagicMock()
        mock_message_repo.create = AsyncMock(return_value=saved_user_msg)
        mock_message_repo.count_by_conversation = AsyncMock(return_value=5)
        mock_message_repo.get_recent_for_context = AsyncMock()

        mock_conversation_repo = MagicMock()
        mock_conversation_repo.update_last_user_message_at = AsyncMock()
        mock_conversation_repo.get_by_id = AsyncMock(
            return_value={"id": "conv_1", "status": ConversationStatus.OPEN.value}
        )

        with (
            patch(
                "app.api.conversation.chat_message_service.manager.broadcast",
                new=AsyncMock(),
            ),
            patch(
                "app.api.conversation.chat_message_service.get_rag_chain",
            ) as mock_get_rag_chain,
        ):
            service = ChatMessageService(
                mock_message_repo,
                mock_conversation_repo,
                MagicMock(),
                MagicMock(),
                mock_pii_service(),
                mock_audit_service(),
            )

            events = []
            async for event in service.stream_assistant_response(
                "conv_1", "ent_1", "Are you there?", requester_role=UserRole.USER
            ):
                events.append(event)

        mock_message_repo.get_recent_for_context.assert_not_called()
        mock_get_rag_chain.assert_not_called()
        final_payload = json.loads(events[-1].replace("data: ", "").strip())
        assert_that(final_payload["done"], is_(True))
        assert_that(final_payload["content"], equal_to(""))

    @pytest.mark.asyncio
    async def test_given_sources_when_streaming_then_appends_citations_and_persists_sources(
        self,
    ):
        saved_user_msg = {
            "id": "msg_1",
            "conversation_id": "conv_1",
            "enterprise_id": "ent_1",
            "role": "user",
            "content": "help me",
            "response_type": None,
            "total_tokens": None,
            "sources": [],
            "created_at": datetime.now(UTC),
        }
        saved_assistant_msg = {**saved_user_msg, "id": "msg_2", "role": "assistant"}

        mock_message_repo = MagicMock()
        mock_message_repo.create = AsyncMock(
            side_effect=[saved_user_msg, saved_assistant_msg]
        )
        mock_message_repo.count_by_conversation = AsyncMock(return_value=5)
        mock_message_repo.get_recent_for_context = AsyncMock(return_value=[])

        mock_conversation_repo = MagicMock()
        mock_conversation_repo.update_last_user_message_at = AsyncMock()
        mock_conversation_repo.get_by_id = AsyncMock(
            return_value={"id": "conv_1", "status": "bot"}
        )

        mock_usage = MagicMock()
        mock_usage.plan_type = PlanType.TRIAL
        mock_org_settings_service = MagicMock()
        mock_org_settings_service.ensure_can_reply = AsyncMock(return_value=True)
        mock_org_settings_service.get_usage_summary = AsyncMock(return_value=mock_usage)
        mock_org_settings_service.add_usage_cost = AsyncMock()
        mock_org_settings_service.can_role_view_reference_docs = AsyncMock(
            return_value=True
        )
        mock_org_settings_service.can_role_view_reference_highlights = AsyncMock(
            return_value=True
        )

        async def _mock_astream(
            query,
            enterprise_id,
            chat_history,
            conversation_mode="customer",
            response_language=None,
        ):
            _ = conversation_mode
            yield "Shipping to the repair center is free."

        mock_rag_chain = MagicMock()
        mock_rag_chain.astream = _mock_astream
        mock_rag_chain.determine_response_type = MagicMock(return_value="answered")
        mock_rag_chain.sources = [
            SourceReference(
                document_id="doc-1",
                filename="terms.txt",
                snippet="Shipping to the repair center is free for approved warranty claims.",
            )
        ]

        mock_token_counter = MagicMock()
        mock_token_counter.calculate_total_tokens = MagicMock(return_value=50)
        mock_token_counter.count_tokens = MagicMock(return_value=25)

        with (
            patch(
                "app.api.conversation.chat_message_service.manager.broadcast",
                new=AsyncMock(),
            ),
            patch(
                "app.api.conversation.chat_message_service.get_rag_chain",
                return_value=mock_rag_chain,
            ),
            patch(
                "app.api.conversation.chat_message_service.get_token_counter",
                return_value=mock_token_counter,
            ),
        ):
            service = ChatMessageService(
                mock_message_repo,
                mock_conversation_repo,
                mock_org_settings_service,
                MagicMock(),
                mock_pii_service(),
                mock_audit_service(),
            )

            events = []
            async for event in service.stream_assistant_response(
                "conv_1", "ent_1", "help me", requester_role=UserRole.USER
            ):
                events.append(event)

        final_payload = json.loads(events[-1].replace("data: ", "").strip())
        assert_that(final_payload["sources"], has_length(1))

        saved_message = mock_message_repo.create.await_args_list[-1].args[0]
        assert_that(
            saved_message["content"],
            contains_string(
                "[Shipping to the repair center is free.](#source?documentId=doc-1"
            ),
        )
        assert_that("(terms.txt)](#source?" in saved_message["content"], is_(False))
        assert_that(saved_message["sources"], has_length(1))

    def test_given_unrelated_source_when_appending_citations_then_does_not_link_or_keep_source(
        self,
    ):
        service = ChatMessageService(
            MagicMock(),
            MagicMock(),
            MagicMock(),
            MagicMock(),
            mock_pii_service(),
            mock_audit_service(),
        )

        content = (
            "I'm a customer support assistant here to help. I don't have a gender."
        )
        sources = [
            SourceReference(
                document_id="doc-1",
                filename="sample.txt",
                snippet=(
                    "Sample AI Interaction User: My smart light is not working. "
                    "AI: Please try restarting your router and the device."
                ),
            )
        ]

        attributed_content, cited_sources = service._append_source_citations(
            content, sources
        )

        assert_that(attributed_content, equal_to(content))
        assert_that(cited_sources, has_length(0))

    @pytest.mark.asyncio
    async def test_given_highlights_disabled_when_streaming_then_keeps_sources_without_inline_links(
        self,
    ):
        saved_user_msg = {
            "id": "msg_1",
            "conversation_id": "conv_1",
            "enterprise_id": "ent_1",
            "role": "user",
            "content": "help me",
            "response_type": None,
            "total_tokens": None,
            "sources": [],
            "created_at": datetime.now(UTC),
        }
        saved_assistant_msg = {**saved_user_msg, "id": "msg_2", "role": "assistant"}

        mock_message_repo = MagicMock()
        mock_message_repo.create = AsyncMock(
            side_effect=[saved_user_msg, saved_assistant_msg]
        )
        mock_message_repo.count_by_conversation = AsyncMock(return_value=5)
        mock_message_repo.get_recent_for_context = AsyncMock(return_value=[])

        mock_conversation_repo = MagicMock()
        mock_conversation_repo.update_last_user_message_at = AsyncMock()
        mock_conversation_repo.get_by_id = AsyncMock(
            return_value={"id": "conv_1", "status": "bot"}
        )

        mock_usage = MagicMock()
        mock_usage.plan_type = PlanType.TRIAL
        mock_org_settings_service = MagicMock()
        mock_org_settings_service.ensure_can_reply = AsyncMock(return_value=True)
        mock_org_settings_service.get_usage_summary = AsyncMock(return_value=mock_usage)
        mock_org_settings_service.add_usage_cost = AsyncMock()
        mock_org_settings_service.can_role_view_reference_docs = AsyncMock(
            return_value=True
        )
        mock_org_settings_service.can_role_view_reference_highlights = AsyncMock(
            return_value=False
        )

        async def _mock_astream(
            query,
            enterprise_id,
            chat_history,
            conversation_mode="customer",
            response_language=None,
        ):
            _ = conversation_mode
            yield "Shipping to the repair center is free."

        mock_rag_chain = MagicMock()
        mock_rag_chain.astream = _mock_astream
        mock_rag_chain.determine_response_type = MagicMock(return_value="answered")
        mock_rag_chain.sources = [
            SourceReference(
                document_id="doc-1",
                filename="terms.txt",
                snippet="Shipping to the repair center is free for approved warranty claims.",
            )
        ]

        mock_token_counter = MagicMock()
        mock_token_counter.calculate_total_tokens = MagicMock(return_value=50)
        mock_token_counter.count_tokens = MagicMock(return_value=25)

        with (
            patch(
                "app.api.conversation.chat_message_service.manager.broadcast",
                new=AsyncMock(),
            ),
            patch(
                "app.api.conversation.chat_message_service.get_rag_chain",
                return_value=mock_rag_chain,
            ),
            patch(
                "app.api.conversation.chat_message_service.get_token_counter",
                return_value=mock_token_counter,
            ),
        ):
            service = ChatMessageService(
                mock_message_repo,
                mock_conversation_repo,
                mock_org_settings_service,
                MagicMock(),
                mock_pii_service(),
                mock_audit_service(),
            )

            events = []
            async for event in service.stream_assistant_response(
                "conv_1", "ent_1", "help me", requester_role=UserRole.USER
            ):
                events.append(event)

        final_payload = json.loads(events[-1].replace("data: ", "").strip())
        assert_that(final_payload["sources"], has_length(1))
        assert_that("#source?" in final_payload["content"], is_(False))
        assert_that(
            final_payload["content"], equal_to("Shipping to the repair center is free.")
        )

        saved_message = mock_message_repo.create.await_args_list[-1].args[0]
        assert_that(saved_message["sources"], has_length(1))
        assert_that("#source?" in saved_message["content"], is_(True))

    @pytest.mark.asyncio
    async def test_given_not_answered_response_when_sources_retrieved_then_omits_sources(
        self,
    ):
        saved_user_msg = {
            "id": "msg_1",
            "conversation_id": "conv_1",
            "enterprise_id": "ent_1",
            "role": "user",
            "content": "help me",
            "response_type": None,
            "total_tokens": None,
            "sources": [],
            "created_at": datetime.now(UTC),
        }
        saved_assistant_msg = {**saved_user_msg, "id": "msg_2", "role": "assistant"}

        mock_message_repo = MagicMock()
        mock_message_repo.create = AsyncMock(
            side_effect=[saved_user_msg, saved_assistant_msg]
        )
        mock_message_repo.count_by_conversation = AsyncMock(return_value=5)
        mock_message_repo.get_recent_for_context = AsyncMock(return_value=[])

        mock_conversation_repo = MagicMock()
        mock_conversation_repo.update_last_user_message_at = AsyncMock()
        mock_conversation_repo.get_by_id = AsyncMock(
            return_value={"id": "conv_1", "status": "bot"}
        )

        mock_usage = MagicMock()
        mock_usage.plan_type = PlanType.TRIAL
        mock_org_settings_service = MagicMock()
        mock_org_settings_service.ensure_can_reply = AsyncMock(return_value=True)
        mock_org_settings_service.get_usage_summary = AsyncMock(return_value=mock_usage)
        mock_org_settings_service.add_usage_cost = AsyncMock()
        mock_org_settings_service.can_role_view_reference_docs = AsyncMock(
            return_value=True
        )
        mock_org_settings_service.can_role_view_reference_highlights = AsyncMock(
            return_value=True
        )

        async def _mock_astream(
            query,
            enterprise_id,
            chat_history,
            conversation_mode="customer",
            response_language=None,
        ):
            _ = conversation_mode
            yield "I can connect you with a support specialist."

        mock_rag_chain = MagicMock()
        mock_rag_chain.astream = _mock_astream
        mock_rag_chain.determine_response_type = MagicMock(return_value="not_answered")
        mock_rag_chain.sources = [
            SourceReference(
                document_id="doc-1",
                filename="terms.txt",
                snippet="Shipping to the repair center is free.",
            )
        ]

        mock_token_counter = MagicMock()
        mock_token_counter.calculate_total_tokens = MagicMock(return_value=50)
        mock_token_counter.count_tokens = MagicMock(return_value=25)

        with (
            patch(
                "app.api.conversation.chat_message_service.manager.broadcast",
                new=AsyncMock(),
            ),
            patch(
                "app.api.conversation.chat_message_service.get_rag_chain",
                return_value=mock_rag_chain,
            ),
            patch(
                "app.api.conversation.chat_message_service.get_token_counter",
                return_value=mock_token_counter,
            ),
        ):
            service = ChatMessageService(
                mock_message_repo,
                mock_conversation_repo,
                mock_org_settings_service,
                MagicMock(),
                mock_pii_service(),
                mock_audit_service(),
            )

            events = []
            async for event in service.stream_assistant_response(
                "conv_1", "ent_1", "help me", requester_role=UserRole.USER
            ):
                events.append(event)

        final_payload = json.loads(events[-1].replace("data: ", "").strip())
        assert_that(final_payload["response_type"], equal_to("not_answered"))
        assert_that(final_payload["sources"], has_length(0))
        assert_that("#source?" in final_payload["content"], is_(False))

        saved_message = mock_message_repo.create.await_args_list[-1].args[0]
        assert_that(saved_message["sources"], has_length(0))
        assert_that("#source?" in saved_message["content"], is_(False))

    def test_given_multiline_answer_when_appending_citations_then_links_only_supported_line(
        self,
    ):
        service = ChatMessageService(
            MagicMock(),
            MagicMock(),
            MagicMock(),
            MagicMock(),
            mock_pii_service(),
            mock_audit_service(),
        )

        content = (
            "Hi! To create an account:\n\n"
            "Click Sign Up on the homepage\n"
            "Enter your email and password\n"
            "Verify your email using the link sent to your inbox\n"
            "If you don't receive the email, check your spam folder or request a new one."
        )
        sources = [
            SourceReference(
                document_id="doc-1",
                filename="account.txt",
                snippet=(
                    "To create an account: Click Sign Up on the homepage. "
                    "Enter your email and password. Verify your email using "
                    "the link sent to your inbox."
                ),
            )
        ]

        attributed_content, cited_sources = service._append_source_citations(
            content, sources
        )

        assert_that(
            attributed_content,
            contains_string(
                "[Verify your email using the link sent to your inbox]"
                "(#source?documentId=doc-1"
            ),
        )
        assert_that("(account.txt)](#source?" in attributed_content, is_(False))
        assert_that(
            attributed_content, contains_string("Enter your email and password")
        )
        assert_that(cited_sources, has_length(1))

    def test_given_multiple_supported_claims_from_same_source_then_keeps_all_highlights(
        self,
    ):
        service = ChatMessageService(
            MagicMock(),
            MagicMock(),
            MagicMock(),
            MagicMock(),
            mock_pii_service(),
            mock_audit_service(),
        )

        content = (
            "KTU was founded in 1922. "
            "KTU is located in Kaunas. "
            "KTU focuses on engineering and information technologies."
        )
        sources = [
            SourceReference(
                document_id="doc-1",
                filename="ktu.txt",
                snippet=(
                    "KTU was founded in 1922. KTU is located in Kaunas. "
                    "KTU focuses on engineering and information technologies."
                ),
            )
        ]

        attributed_content, cited_sources = service._append_source_citations(
            content, sources
        )

        assert_that(attributed_content.count("#source?documentId=doc-1"), equal_to(3))
        assert_that(cited_sources, has_length(1))
        assert_that(cited_sources[0].highlight_texts, has_length(3))

    @pytest.mark.asyncio
    async def test_given_sources_when_visibility_disabled_then_omits_sources_and_inline_links(
        self,
    ):
        saved_user_msg = {
            "id": "msg_1",
            "conversation_id": "conv_1",
            "enterprise_id": "ent_1",
            "role": "user",
            "content": "help me",
            "response_type": None,
            "total_tokens": None,
            "sources": [],
            "created_at": datetime.now(UTC),
        }
        saved_assistant_msg = {**saved_user_msg, "id": "msg_2", "role": "assistant"}

        mock_message_repo = MagicMock()
        mock_message_repo.create = AsyncMock(
            side_effect=[saved_user_msg, saved_assistant_msg]
        )
        mock_message_repo.count_by_conversation = AsyncMock(return_value=5)
        mock_message_repo.get_recent_for_context = AsyncMock(return_value=[])

        mock_conversation_repo = MagicMock()
        mock_conversation_repo.update_last_user_message_at = AsyncMock()
        mock_conversation_repo.get_by_id = AsyncMock(
            return_value={"id": "conv_1", "status": "bot"}
        )

        mock_usage = MagicMock()
        mock_usage.plan_type = PlanType.TRIAL
        mock_org_settings_service = MagicMock()
        mock_org_settings_service.ensure_can_reply = AsyncMock(return_value=True)
        mock_org_settings_service.get_usage_summary = AsyncMock(return_value=mock_usage)
        mock_org_settings_service.add_usage_cost = AsyncMock()
        mock_org_settings_service.can_role_view_reference_docs = AsyncMock(
            return_value=False
        )
        mock_org_settings_service.can_role_view_reference_highlights = AsyncMock(
            return_value=False
        )

        async def _mock_astream(
            query,
            enterprise_id,
            chat_history,
            conversation_mode="customer",
            response_language=None,
        ):
            _ = conversation_mode
            yield "Shipping to the repair center is free."

        mock_rag_chain = MagicMock()
        mock_rag_chain.astream = _mock_astream
        mock_rag_chain.determine_response_type = MagicMock(return_value="answered")
        mock_rag_chain.sources = [
            SourceReference(
                document_id="doc-1",
                filename="terms.txt",
                snippet="Shipping to the repair center is free for approved warranty claims.",
            )
        ]

        mock_token_counter = MagicMock()
        mock_token_counter.calculate_total_tokens = MagicMock(return_value=50)
        mock_token_counter.count_tokens = MagicMock(return_value=25)

        with (
            patch(
                "app.api.conversation.chat_message_service.manager.broadcast",
                new=AsyncMock(),
            ),
            patch(
                "app.api.conversation.chat_message_service.get_rag_chain",
                return_value=mock_rag_chain,
            ),
            patch(
                "app.api.conversation.chat_message_service.get_token_counter",
                return_value=mock_token_counter,
            ),
        ):
            service = ChatMessageService(
                mock_message_repo,
                mock_conversation_repo,
                mock_org_settings_service,
                MagicMock(),
                mock_pii_service(),
                mock_audit_service(),
            )

            events = []
            async for event in service.stream_assistant_response(
                "conv_1", "ent_1", "help me", requester_role=UserRole.USER
            ):
                events.append(event)

        final_payload = json.loads(events[-1].replace("data: ", "").strip())
        assert_that(final_payload["sources"], has_length(0))
        assert_that("#source?" in final_payload["content"], is_(False))

        saved_message = mock_message_repo.create.await_args_list[-1].args[0]
        assert_that(saved_message["sources"], has_length(1))
        assert_that("#source?" in saved_message["content"], is_(True))


class TestLithuanianHandoffPhrases:
    """
    Moved here when `test_rights_commands.py` was deleted with the slash
    commands. `_is_live_support_request` survives that deletion: a visitor
    typing "connect me to a person" is expressing intent in ordinary language,
    and that keeps working whether or not they find the button.
    """

    @staticmethod
    def _service() -> ChatMessageService:
        return ChatMessageService(
            MagicMock(),
            MagicMock(),
            MagicMock(),
            MagicMock(),
            mock_pii_service(),
            mock_audit_service(),
        )

    @pytest.mark.parametrize(
        "message",
        [
            "noriu kalbėti su žmogumi",
            "sujunkite mane su žmogumi",
            "ar galiu gauti operatoriaus pagalbą",
            "noriu konsultanto",
            "klientų aptarnavimas prašau",
            "reikia gyvo žmogaus",
        ],
    )
    def test_given_lithuanian_request_then_detected_as_handoff(self, message):
        """
        Lithuania is the primary market. Before these patterns existed, the
        human-escape route was only reachable by users who happened to type in
        English.
        """
        assert self._service()._is_live_support_request(message) is True

    @pytest.mark.parametrize(
        "message",
        [
            "kokia jūsų darbo laiko trukmė",
            "kiek kainuoja prenumerata",
            f"mano el. paštas yra {VALID_EMAILS[0]}",
        ],
    )
    def test_given_ordinary_lithuanian_question_then_not_a_handoff(self, message):
        assert self._service()._is_live_support_request(message) is False


class TestSlashCommandsAreOrdinaryMessages:
    """
    The commands are gone (epic 03). Typing one must now be an ordinary chat
    message that reaches the model, not an intercepted directive.
    """

    @pytest.mark.parametrize(
        "command", ["/mydata", "/deletemydata", "/human", "  /MyData  "]
    )
    def test_given_a_former_command_then_no_interception_hook_exists(self, command):
        service = TestLithuanianHandoffPhrases._service()

        assert not hasattr(service, "_match_command")
        assert not hasattr(service, "_handle_command")

    def test_given_answer_type_enum_then_rights_directives_are_gone(self):
        assert not hasattr(AnswerType, "DATA_EXPORT_OFFER")
        assert not hasattr(AnswerType, "DATA_ERASURE_OFFER")

    def test_given_audit_action_enum_then_rights_command_member_survives(self):
        """Deliberately kept: the audit log is append-only and hash-chained, so
        historical records naming this action must still deserialise."""
        from app.api.audit.models import AuditAction

        assert AuditAction.RIGHTS_COMMAND.value == "rights.command"


def _settings(**overrides) -> OrgSettingsResponse:
    defaults = dict(
        id="settings_1",
        enterprise_id="ent_1",
        title="Test Org",
        default_language="en",
        enabled_languages=["en"],
    )
    defaults.update(overrides)
    return OrgSettingsResponse(**defaults)


def _service_with_settings(settings: OrgSettingsResponse) -> ChatMessageService:
    org_settings_service = MagicMock()
    org_settings_service.get_by_enterprise_id = AsyncMock(return_value=settings)
    return ChatMessageService(
        MagicMock(),
        MagicMock(),
        org_settings_service,
        MagicMock(),
        mock_pii_service(),
        mock_audit_service(),
    )


class TestUnansweredOutcome:
    """
    The single helper that all five unanswered paths go through.

    Before it, `stream_assistant_response` hand-built a handoff proposal in
    five places -- the live-support phrase, the trial reply-cost limit, RAG
    chain init failure, an empty model response, and the catch-all around the
    streaming loop. Consulting the escalation mode in one place is what makes
    the mode switch apply everywhere rather than only on the happy path.
    """

    @pytest.mark.asyncio
    async def test_given_handoff_mode_then_proposes_a_person(self):
        service = _service_with_settings(_settings())

        content, response_type, answer_type = await service._unanswered_outcome(
            "ent_1", "en"
        )

        assert_that(answer_type, equal_to(AnswerType.HANDOFF_PROPOSAL))
        assert_that(response_type, equal_to(AssistantResponseType.NOT_ANSWERED))
        assert_that(content, contains_string("support specialist"))

    @pytest.mark.asyncio
    async def test_given_ai_only_mode_then_returns_the_org_fallback(self):
        service = _service_with_settings(
            _settings(
                escalation_mode="ai_only",
                fallback_messages={"en": "We will follow up by email."},
            )
        )

        content, response_type, answer_type = await service._unanswered_outcome(
            "ent_1", "en"
        )

        assert_that(answer_type, equal_to(AnswerType.FALLBACK_NOTICE))
        assert_that(content, equal_to("We will follow up by email."))
        # Still NOT_ANSWERED: the assistant genuinely did not answer. Only the
        # answer_type changes, which is what stops the client popping the
        # handoff modal.
        assert_that(response_type, equal_to(AssistantResponseType.NOT_ANSWERED))

    @pytest.mark.asyncio
    async def test_given_ai_only_mode_then_fallback_is_per_language(self):
        service = _service_with_settings(
            _settings(
                escalation_mode="ai_only",
                enabled_languages=["en", "lt"],
                fallback_messages={"en": "English fallback", "lt": "Lietuviškas"},
            )
        )

        content, _, answer_type = await service._unanswered_outcome("ent_1", "lt")

        assert_that(answer_type, equal_to(AnswerType.FALLBACK_NOTICE))
        assert_that(content, equal_to("Lietuviškas"))

    @pytest.mark.asyncio
    async def test_given_ai_only_with_no_message_for_language_then_falls_back_to_default(
        self,
    ):
        service = _service_with_settings(
            _settings(
                escalation_mode="ai_only",
                enabled_languages=["en", "lt"],
                fallback_messages={"en": "English fallback"},
            )
        )

        content, _, answer_type = await service._unanswered_outcome("ent_1", "lt")

        assert_that(answer_type, equal_to(AnswerType.FALLBACK_NOTICE))
        assert_that(content, equal_to("English fallback"))

    @pytest.mark.asyncio
    async def test_given_ai_only_with_no_messages_at_all_then_proposes_a_person(self):
        """Save validation makes this unreachable through the API. If it
        happens anyway, offering a person beats leaving the visitor with
        nothing."""
        service = _service_with_settings(
            _settings(escalation_mode="ai_only", fallback_messages={})
        )

        _, _, answer_type = await service._unanswered_outcome("ent_1", "en")

        assert_that(answer_type, equal_to(AnswerType.HANDOFF_PROPOSAL))

    @pytest.mark.asyncio
    async def test_given_settings_unreadable_then_proposes_a_person(self):
        org_settings_service = MagicMock()
        org_settings_service.get_by_enterprise_id = AsyncMock(
            side_effect=RuntimeError("settings unavailable")
        )
        service = ChatMessageService(
            MagicMock(),
            MagicMock(),
            org_settings_service,
            MagicMock(),
            mock_pii_service(),
            mock_audit_service(),
        )

        _, _, answer_type = await service._unanswered_outcome("ent_1", "en")

        assert_that(answer_type, equal_to(AnswerType.HANDOFF_PROPOSAL))
