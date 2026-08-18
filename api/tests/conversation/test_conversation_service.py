from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from hamcrest import assert_that, equal_to, has_length, is_, is_not, none

from app.api.conversation.conversation_models import (
    ConversationMode,
    ConversationScope,
    ConversationStatus,
    ConversationUpdate,
)
from app.api.conversation.conversation_service import ConversationService
from app.api.enterprise_settings.models import OrgSettingsResponse
from tests.audit.steps import mock_audit_service
from tests.pii.steps import mock_pii_vault_repository


def _make_service(mock_repo, mock_message_repo, user_email="test@example.com"):
    if not isinstance(
        getattr(mock_message_repo, "get_latest_by_conversations", None), AsyncMock
    ):
        mock_message_repo.get_latest_by_conversations = AsyncMock(return_value={})
    mock_user_service = MagicMock()
    mock_user_service.get_by_id = AsyncMock(return_value=MagicMock(email=user_email))
    mock_notification_service = MagicMock()
    mock_notification_service.notify_new_ticket = AsyncMock()
    mock_notification_service.notify_user = AsyncMock()
    mock_org_settings_service = MagicMock()
    mock_org_settings_service.get_by_enterprise_id = AsyncMock(
        return_value=OrgSettingsResponse(
            id="settings_1",
            enterprise_id="ent_1",
            title="Test Org",
            default_language="en",
            enabled_languages=["en"],
        )
    )
    return ConversationService(
        mock_repo,
        mock_message_repo,
        mock_user_service,
        mock_notification_service,
        mock_org_settings_service,
        mock_audit_service(),
        mock_pii_vault_repository(),
    )


class TestConversationService:
    @pytest.mark.asyncio
    async def test_given_valid_data_when_creating_then_sets_bot_status(self):
        mock_repo = MagicMock()
        mock_repo.create = AsyncMock(
            return_value={
                "id": "test_id",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "creator_email": "test@example.com",
                "title": None,
                "status": "bot",
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        mock_message_repo = MagicMock()
        mock_message_repo.create = AsyncMock(return_value={})
        service = _make_service(mock_repo, mock_message_repo)
        result = await service.create(user_id="user_1", enterprise_id="ent_1")

        assert_that(result.status, equal_to(ConversationStatus.BOT))

    @pytest.mark.asyncio
    async def test_given_valid_data_when_creating_then_sets_timestamps(self):
        mock_repo = MagicMock()
        mock_repo.create = AsyncMock(
            return_value={
                "id": "test_id",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "creator_email": "test@example.com",
                "title": None,
                "status": "bot",
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        mock_message_repo = MagicMock()
        mock_message_repo.create = AsyncMock(return_value={})
        service = _make_service(mock_repo, mock_message_repo)
        await service.create(user_id="user_1", enterprise_id="ent_1")

        call_args = mock_repo.create.call_args[0][0]
        assert_that(call_args["created_at"], is_not(none()))
        assert_that(call_args["updated_at"], is_not(none()))

    @pytest.mark.asyncio
    async def test_given_valid_data_when_creating_then_stores_creator_email(self):
        mock_repo = MagicMock()
        mock_repo.create = AsyncMock(
            return_value={
                "id": "test_id",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "creator_email": "creator@example.com",
                "title": None,
                "status": "bot",
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        mock_message_repo = MagicMock()
        mock_message_repo.create = AsyncMock(return_value={})
        service = _make_service(
            mock_repo, mock_message_repo, user_email="creator@example.com"
        )

        await service.create(user_id="user_1", enterprise_id="ent_1")

        call_args = mock_repo.create.call_args[0][0]
        assert_that(call_args["creator_email"], equal_to("creator@example.com"))
        assert_that(call_args["status"], equal_to("bot"))

    @pytest.mark.asyncio
    async def test_given_lithuanian_default_language_when_creating_customer_conversation_then_saves_lithuanian_greeting(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.create = AsyncMock(
            return_value={
                "id": "test_id",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "creator_email": "test@example.com",
                "title": None,
                "status": "bot",
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        mock_message_repo = MagicMock()
        mock_message_repo.create = AsyncMock(return_value={})
        service = _make_service(mock_repo, mock_message_repo)
        service.org_settings_service.get_by_enterprise_id = AsyncMock(
            return_value=OrgSettingsResponse(
                id="settings_1",
                enterprise_id="ent_1",
                title="Test Org",
                default_language="lt",
                enabled_languages=["en", "lt"],
            )
        )

        with patch("app.api.conversation.conversation_service.random.choice") as pick:
            pick.side_effect = lambda messages: messages[0]
            await service.create(user_id="user_1", enterprise_id="ent_1")

        message_payload = mock_message_repo.create.await_args.args[0]
        assert_that(
            message_payload["content"],
            equal_to(
                "Sveiki! Esu dirbtinio intelekto (DI) asistentas. "
                "Kuo galiu jums padėti šiandien?"
            ),
        )

    def test_given_configured_greetings_then_every_message_discloses_ai(self):
        from app.api.infrastructure.langchain.config import LangChainConfig

        for greeting in LangChainConfig.greeting_messages("en"):
            assert "AI assistant" in greeting
        for greeting in LangChainConfig.greeting_messages("lt"):
            assert "dirbtinio intelekto (DI) asistent" in greeting

    @pytest.mark.asyncio
    async def test_given_internal_conversation_when_creating_then_skips_greeting(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.create = AsyncMock(
            return_value={
                "id": "test_id",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "creator_email": "test@example.com",
                "title": None,
                "status": "bot",
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        mock_message_repo = MagicMock()
        mock_message_repo.create = AsyncMock(return_value={})
        service = _make_service(mock_repo, mock_message_repo)

        await service.create(
            user_id="user_1",
            enterprise_id="ent_1",
            mode=ConversationMode.INTERNAL,
        )

        mock_message_repo.create.assert_not_called()

    @pytest.mark.asyncio
    async def test_given_existing_conversation_when_get_by_id_then_returns_response(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_id = AsyncMock(
            return_value={
                "id": "test_id",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "title": "Test Title",
                "status": "bot",
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        mock_message_repo = MagicMock()
        service = _make_service(mock_repo, mock_message_repo)

        result = await service.get_by_id("test_id")

        assert_that(result.id, equal_to("test_id"))
        assert_that(result.title, equal_to("Test Title"))

    @pytest.mark.asyncio
    async def test_given_nonexistent_conversation_when_get_by_id_then_returns_none(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_id = AsyncMock(return_value=None)
        mock_message_repo = MagicMock()
        service = _make_service(mock_repo, mock_message_repo)

        result = await service.get_by_id("nonexistent")

        assert_that(result, is_(none()))

    @pytest.mark.asyncio
    async def test_given_conversations_when_list_then_returns_paginated_response(self):
        mock_repo = MagicMock()
        mock_repo.get_by_user = AsyncMock(
            return_value=(
                [
                    {
                        "id": "conv_1",
                        "user_id": "user_1",
                        "enterprise_id": "ent_1",
                        "title": None,
                        "status": "bot",
                        "created_at": datetime.now(UTC),
                        "updated_at": datetime.now(UTC),
                    }
                ],
                1,
            )
        )
        mock_message_repo = MagicMock()
        service = _make_service(mock_repo, mock_message_repo)

        result = await service.list_conversations("user_1", page=1, page_size=20)

        assert_that(result.conversations, has_length(1))
        assert_that(result.total, equal_to(1))
        assert_that(result.has_more, is_(False))

    @pytest.mark.asyncio
    async def test_given_conversations_when_list_then_adds_latest_message_preview(self):
        now = datetime.now(UTC)
        mock_repo = MagicMock()
        mock_repo.get_by_user = AsyncMock(
            return_value=(
                [
                    {
                        "id": "conv_1",
                        "user_id": "user_1",
                        "enterprise_id": "ent_1",
                        "title": "Delivery",
                        "status": "bot",
                        "created_at": now,
                        "updated_at": now,
                    }
                ],
                1,
            )
        )
        mock_message_repo = MagicMock()
        mock_message_repo.get_latest_by_conversations = AsyncMock(
            return_value={
                "conv_1": {
                    "content": "Your order is on the way.",
                    "created_at": now,
                }
            }
        )
        service = _make_service(mock_repo, mock_message_repo)

        result = await service.list_conversations("user_1")

        assert_that(
            result.conversations[0].last_message_preview,
            equal_to("Your order is on the way."),
        )
        assert_that(result.conversations[0].last_message_at, equal_to(now))

    @pytest.mark.asyncio
    async def test_given_org_conversations_when_list_org_then_returns_all_for_enterprise(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_enterprise = AsyncMock(
            return_value=(
                [
                    {
                        "id": "conv_1",
                        "user_id": "user_1",
                        "enterprise_id": "ent_1",
                        "creator_email": "a@test.com",
                        "title": None,
                        "status": "bot",
                        "created_at": datetime.now(UTC),
                        "updated_at": datetime.now(UTC),
                    },
                    {
                        "id": "conv_2",
                        "user_id": "user_2",
                        "enterprise_id": "ent_1",
                        "creator_email": "b@test.com",
                        "title": None,
                        "status": "open",
                        "created_at": datetime.now(UTC),
                        "updated_at": datetime.now(UTC),
                    },
                ],
                2,
            )
        )
        mock_message_repo = MagicMock()
        service = _make_service(mock_repo, mock_message_repo)

        result = await service.list_org_conversations("ent_1", page=1, page_size=20)

        assert_that(result.conversations, has_length(2))
        assert_that(result.total, equal_to(2))
        assert_that(result.has_more, is_(False))
        assert_that(result.conversations[0].creator_email, equal_to("a@test.com"))

    @pytest.mark.asyncio
    async def test_given_update_data_when_updating_then_modifies_fields(self):
        mock_repo = MagicMock()
        mock_repo.update = AsyncMock(
            return_value={
                "id": "test_id",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "title": "Updated Title",
                "status": "closed",
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        mock_message_repo = MagicMock()
        service = _make_service(mock_repo, mock_message_repo)
        update_data = ConversationUpdate(
            title="Updated Title", status=ConversationStatus.CLOSED
        )

        result = await service.update("test_id", update_data)

        assert_that(result.title, equal_to("Updated Title"))
        assert_that(result.status, equal_to(ConversationStatus.CLOSED))

    @pytest.mark.asyncio
    async def test_given_conversation_when_delete_then_also_deletes_messages(self):
        mock_repo = MagicMock()
        mock_repo.delete = AsyncMock(return_value=True)
        # delete() now reads the conversation first, so the tombstone can record
        # which enterprise the purge belonged to.
        mock_repo.get_by_id = AsyncMock(
            return_value={"id": "test_id", "enterprise_id": "ent_1"}
        )
        mock_message_repo = MagicMock()
        mock_message_repo.delete_by_conversation = AsyncMock(return_value=5)
        service = _make_service(mock_repo, mock_message_repo)
        service.pii_vault_repository.delete_by_conversation = AsyncMock(return_value=2)

        result = await service.delete("test_id")

        assert_that(result, is_(True))
        mock_message_repo.delete_by_conversation.assert_called_once_with("test_id")
        service.audit.record.assert_awaited_once()
        tombstone = service.audit.record.await_args.kwargs
        # The PII vault is purged with the conversation rather than left to age
        # out on its 24h TTL, so it is part of the tombstone too.
        assert_that(
            tombstone["records_purged"],
            equal_to({"conversations": 1, "chat_messages": 5, "pii_token_map": 2}),
        )

    @pytest.mark.asyncio
    async def test_given_valid_data_when_creating_then_initializes_last_user_message_at_as_none(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.create = AsyncMock(
            return_value={
                "id": "test_id",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "creator_email": "test@example.com",
                "title": None,
                "status": "bot",
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        mock_message_repo = MagicMock()
        mock_message_repo.create = AsyncMock(return_value={})
        service = _make_service(mock_repo, mock_message_repo)

        await service.create(user_id="user_1", enterprise_id="ent_1")

        call_args = mock_repo.create.call_args[0][0]
        assert_that("last_user_message_at" in call_args, is_(True))
        assert_that(call_args["last_user_message_at"], is_(none()))

    @pytest.mark.asyncio
    async def test_given_bot_conversation_when_opening_then_sets_last_user_message_at(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_id = AsyncMock(
            return_value={
                "id": "conv_1",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "title": None,
                "status": ConversationStatus.BOT.value,
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        mock_repo.update = AsyncMock(
            return_value={
                "id": "conv_1",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "title": None,
                "status": ConversationStatus.OPEN.value,
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
                "last_user_message_at": datetime.now(UTC),
            }
        )
        mock_message_repo = MagicMock()

        with patch(
            "app.api.conversation.conversation_service.manager.broadcast",
            new=AsyncMock(),
        ):
            service = _make_service(mock_repo, mock_message_repo)
            await service.open("conv_1", "user_1")

        update_payload = mock_repo.update.call_args[0][1]
        assert_that("last_user_message_at" in update_payload, is_(True))
        assert_that(update_payload["last_user_message_at"], is_not(none()))
        assert_that(update_payload["status"], equal_to(ConversationStatus.OPEN.value))

    @pytest.mark.asyncio
    async def test_given_valid_data_when_creating_then_broadcasts_org_conversation_upsert(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.create = AsyncMock(
            return_value={
                "id": "conv_1",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "creator_email": "creator@example.com",
                "title": None,
                "status": ConversationStatus.BOT.value,
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        mock_message_repo = MagicMock()
        mock_message_repo.create = AsyncMock(return_value={})

        with patch(
            "app.api.conversation.conversation_service.enterprise_events_manager.broadcast",
            new=AsyncMock(),
        ) as mock_enterprise_broadcast:
            service = _make_service(mock_repo, mock_message_repo)
            await service.create(user_id="user_1", enterprise_id="ent_1")

        mock_enterprise_broadcast.assert_awaited_once()
        payload, target_enterprise_id = mock_enterprise_broadcast.await_args.args
        assert_that(target_enterprise_id, equal_to("ent_1"))
        assert_that(payload["type"], equal_to("conversation_upsert"))

    @pytest.mark.asyncio
    async def test_given_bot_conversation_when_opening_then_broadcasts_org_conversation_upsert(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_id = AsyncMock(
            return_value={
                "id": "conv_1",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "title": None,
                "status": ConversationStatus.BOT.value,
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        mock_repo.update = AsyncMock(
            return_value={
                "id": "conv_1",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "title": None,
                "status": ConversationStatus.OPEN.value,
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
                "last_user_message_at": datetime.now(UTC),
            }
        )
        mock_message_repo = MagicMock()

        with (
            patch(
                "app.api.conversation.conversation_service.manager.broadcast",
                new=AsyncMock(),
            ),
            patch(
                "app.api.conversation.conversation_service.enterprise_events_manager.broadcast",
                new=AsyncMock(),
            ) as mock_enterprise_broadcast,
        ):
            service = _make_service(mock_repo, mock_message_repo)
            await service.open("conv_1", "user_1")

        mock_enterprise_broadcast.assert_awaited_once()
        payload, target_enterprise_id = mock_enterprise_broadcast.await_args.args
        assert_that(target_enterprise_id, equal_to("ent_1"))
        assert_that(payload["type"], equal_to("conversation_upsert"))

    @pytest.mark.asyncio
    async def test_given_open_conversation_when_assigning_then_broadcasts_org_conversation_upsert(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_id = AsyncMock(
            return_value={
                "id": "conv_1",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "title": None,
                "status": ConversationStatus.OPEN.value,
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
                "assigned_employee_id": None,
            }
        )
        mock_repo.assign = AsyncMock(
            return_value={
                "id": "conv_1",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "title": None,
                "status": ConversationStatus.EMPLOYEE.value,
                "assigned_employee_id": "emp_1",
                "assigned_employee_email": "emp@test.com",
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        mock_message_repo = MagicMock()

        with (
            patch(
                "app.api.conversation.conversation_service.manager.broadcast",
                new=AsyncMock(),
            ),
            patch(
                "app.api.conversation.conversation_service.enterprise_events_manager.broadcast",
                new=AsyncMock(),
            ) as mock_enterprise_broadcast,
        ):
            service = _make_service(mock_repo, mock_message_repo)
            await service.assign("conv_1", "emp_1", "emp@test.com", "ent_1")

        mock_enterprise_broadcast.assert_awaited_once()
        payload, target_enterprise_id = mock_enterprise_broadcast.await_args.args
        assert_that(target_enterprise_id, equal_to("ent_1"))
        assert_that(payload["type"], equal_to("conversation_upsert"))

    @pytest.mark.asyncio
    async def test_given_assigned_conversation_when_unassigning_then_broadcasts_org_conversation_upsert(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_id = AsyncMock(
            return_value={
                "id": "conv_1",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "title": None,
                "status": ConversationStatus.EMPLOYEE.value,
                "assigned_employee_id": "emp_1",
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        mock_repo.unassign = AsyncMock(
            return_value={
                "id": "conv_1",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "title": None,
                "status": ConversationStatus.OPEN.value,
                "assigned_employee_id": None,
                "assigned_employee_email": None,
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        mock_message_repo = MagicMock()
        mock_message_repo.create = AsyncMock(
            return_value={"id": "msg_1", "created_at": datetime.now(UTC)}
        )

        with (
            patch(
                "app.api.conversation.conversation_service.manager.broadcast",
                new=AsyncMock(),
            ),
            patch(
                "app.api.conversation.conversation_service.enterprise_events_manager.broadcast",
                new=AsyncMock(),
            ) as mock_enterprise_broadcast,
        ):
            service = _make_service(mock_repo, mock_message_repo)
            await service.unassign("conv_1", "emp_1")

        mock_enterprise_broadcast.assert_awaited_once()
        payload, target_enterprise_id = mock_enterprise_broadcast.await_args.args
        assert_that(target_enterprise_id, equal_to("ent_1"))
        assert_that(payload["type"], equal_to("conversation_upsert"))

    @pytest.mark.asyncio
    async def test_given_assigned_conversation_when_closing_then_broadcasts_org_conversation_upsert(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_id = AsyncMock(
            return_value={
                "id": "conv_1",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "title": None,
                "status": ConversationStatus.EMPLOYEE.value,
                "assigned_employee_id": "emp_1",
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        mock_repo.update = AsyncMock(
            return_value={
                "id": "conv_1",
                "user_id": "user_1",
                "enterprise_id": "ent_1",
                "title": None,
                "status": ConversationStatus.CLOSED.value,
                "assigned_employee_id": "emp_1",
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        mock_message_repo = MagicMock()

        with (
            patch(
                "app.api.conversation.conversation_service.manager.broadcast",
                new=AsyncMock(),
            ),
            patch(
                "app.api.conversation.conversation_service.enterprise_events_manager.broadcast",
                new=AsyncMock(),
            ) as mock_enterprise_broadcast,
        ):
            service = _make_service(mock_repo, mock_message_repo)
            await service.close("conv_1", "emp_1")

        mock_enterprise_broadcast.assert_awaited_once()
        payload, target_enterprise_id = mock_enterprise_broadcast.await_args.args
        assert_that(target_enterprise_id, equal_to("ent_1"))
        assert_that(payload["type"], equal_to("conversation_upsert"))

    @pytest.mark.asyncio
    async def test_given_personal_scope_when_listing_org_conversations_then_passes_employee_to_repository(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_enterprise = AsyncMock(return_value=([], 0))
        service = _make_service(mock_repo, MagicMock())

        await service.list_org_conversations(
            enterprise_id="ent_1",
            scope=ConversationScope.MINE,
            employee_id="emp_1",
        )

        kwargs = mock_repo.get_by_enterprise.await_args.kwargs
        assert_that(kwargs["scope"], equal_to(ConversationScope.MINE.value))
        assert_that(kwargs["employee_id"], equal_to("emp_1"))

    @pytest.mark.asyncio
    async def test_given_personal_scope_without_employee_when_listing_org_conversations_then_rejects(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_enterprise = AsyncMock(return_value=([], 0))
        service = _make_service(mock_repo, MagicMock())

        with pytest.raises(HTTPException) as exc_info:
            await service.list_org_conversations(
                enterprise_id="ent_1",
                scope=ConversationScope.MINE_OR_UNASSIGNED,
                employee_id=None,
            )

        assert_that(exc_info.value.status_code, equal_to(400))

    @pytest.mark.asyncio
    async def test_given_all_scope_when_listing_org_conversations_then_does_not_require_employee(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_enterprise = AsyncMock(return_value=([], 0))
        service = _make_service(mock_repo, MagicMock())

        await service.list_org_conversations(
            enterprise_id="ent_1",
            scope=ConversationScope.ALL,
            employee_id=None,
        )

        kwargs = mock_repo.get_by_enterprise.await_args.kwargs
        assert_that(kwargs["scope"], equal_to(ConversationScope.ALL.value))
