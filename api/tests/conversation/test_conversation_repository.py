from datetime import UTC, datetime, timedelta

import pytest
from hamcrest import assert_that, equal_to, has_key, has_length, is_, is_not, none

from app.api.conversation.conversation_models import (
    ConversationScope,
    ConversationStatus,
)
from app.api.conversation.conversation_repository import ConversationRepository
from tests.conversation.steps import ConversationDataBuilder


class TestConversationRepository:
    @pytest.mark.asyncio
    async def test_given_valid_conversation_data_when_creating_then_stores_and_returns_with_id(
        self, test_db
    ):
        repo = ConversationRepository(test_db)
        conversation_data = ConversationDataBuilder().with_user_id("user_1").build()

        result = await repo.create(conversation_data)

        assert_that(result, has_key("id"))
        assert_that(result["user_id"], equal_to("user_1"))

    @pytest.mark.asyncio
    async def test_given_existing_conversation_when_get_by_id_then_returns_conversation(
        self, test_db
    ):
        repo = ConversationRepository(test_db)
        conversation_data = ConversationDataBuilder().with_user_id("user_2").build()
        created = await repo.create(conversation_data)

        result = await repo.get_by_id(created["id"])

        assert_that(result, is_not(none()))
        assert_that(result["user_id"], equal_to("user_2"))

    @pytest.mark.asyncio
    async def test_given_nonexistent_id_when_get_by_id_then_returns_none(self, test_db):
        repo = ConversationRepository(test_db)

        result = await repo.get_by_id("507f1f77bcf86cd799439011")

        assert_that(result, is_(none()))

    @pytest.mark.asyncio
    async def test_given_multiple_conversations_when_get_by_user_then_returns_filtered_list(
        self, test_db
    ):
        repo = ConversationRepository(test_db)
        await repo.create(
            ConversationDataBuilder()
            .with_user_id("user_a")
            .with_enterprise_id("ent_1")
            .build()
        )
        await repo.create(
            ConversationDataBuilder()
            .with_user_id("user_a")
            .with_enterprise_id("ent_1")
            .build()
        )
        await repo.create(
            ConversationDataBuilder()
            .with_user_id("user_b")
            .with_enterprise_id("ent_1")
            .build()
        )

        result, total = await repo.get_by_user("user_a")

        assert_that(result, has_length(2))
        assert_that(total, equal_to(2))

    @pytest.mark.asyncio
    async def test_given_conversations_with_status_when_filtering_by_status_then_returns_matching(
        self, test_db
    ):
        repo = ConversationRepository(test_db)
        await repo.create(
            ConversationDataBuilder()
            .with_user_id("user_c")
            .with_enterprise_id("ent_2")
            .with_status(ConversationStatus.OPEN)
            .build()
        )
        await repo.create(
            ConversationDataBuilder()
            .with_user_id("user_c")
            .with_enterprise_id("ent_2")
            .with_status(ConversationStatus.CLOSED)
            .build()
        )

        result, total = await repo.get_by_user("user_c", status="open")

        assert_that(result, has_length(1))
        assert_that(total, equal_to(1))

    @pytest.mark.asyncio
    async def test_given_existing_conversation_when_update_title_then_modifies_title(
        self, test_db
    ):
        repo = ConversationRepository(test_db)
        created = await repo.create(ConversationDataBuilder().build())

        result = await repo.update_title(created["id"], "New Title")

        assert_that(result["title"], equal_to("New Title"))

    @pytest.mark.asyncio
    async def test_given_existing_conversation_when_delete_then_removes_document(
        self, test_db
    ):
        repo = ConversationRepository(test_db)
        created = await repo.create(ConversationDataBuilder().build())

        deleted = await repo.delete(created["id"])
        result = await repo.get_by_id(created["id"])

        assert_that(deleted, is_(True))
        assert_that(result, is_(none()))

    @pytest.mark.asyncio
    async def test_given_conversations_when_paginating_then_returns_correct_page(
        self, test_db
    ):
        repo = ConversationRepository(test_db)
        for _i in range(5):
            await repo.create(
                ConversationDataBuilder()
                .with_user_id("user_page")
                .with_enterprise_id("ent_page")
                .build()
            )

        result, total = await repo.get_by_user("user_page", skip=2, limit=2)

        assert_that(result, has_length(2))
        assert_that(total, equal_to(5))

    @pytest.mark.asyncio
    async def test_given_open_conversations_when_get_by_enterprise_then_sorts_by_longest_waiting_first(
        self, test_db
    ):
        repo = ConversationRepository(test_db)
        now = datetime.now(UTC)

        await repo.create(
            ConversationDataBuilder()
            .with_enterprise_id("ent_sort_open")
            .with_status(ConversationStatus.OPEN)
            .with_title("middle")
            .with_last_user_message_at(now - timedelta(minutes=30))
            .build()
        )
        await repo.create(
            ConversationDataBuilder()
            .with_enterprise_id("ent_sort_open")
            .with_status(ConversationStatus.OPEN)
            .with_title("oldest")
            .with_last_user_message_at(now - timedelta(hours=1))
            .build()
        )
        await repo.create(
            ConversationDataBuilder()
            .with_enterprise_id("ent_sort_open")
            .with_status(ConversationStatus.OPEN)
            .with_title("newest")
            .with_last_user_message_at(now - timedelta(minutes=5))
            .build()
        )

        result, _ = await repo.get_by_enterprise(
            "ent_sort_open", status=ConversationStatus.OPEN.value
        )

        assert_that(result[0]["title"], equal_to("oldest"))
        assert_that(result[1]["title"], equal_to("middle"))
        assert_that(result[2]["title"], equal_to("newest"))

    @pytest.mark.asyncio
    async def test_given_closed_conversations_when_get_by_enterprise_then_sorts_by_most_recently_updated_first(
        self, test_db
    ):
        repo = ConversationRepository(test_db)
        now = datetime.now(UTC)

        await repo.create(
            ConversationDataBuilder()
            .with_enterprise_id("ent_sort_closed")
            .with_status(ConversationStatus.CLOSED)
            .with_title("oldest_update")
            .with_updated_at(now - timedelta(hours=2))
            .build()
        )
        await repo.create(
            ConversationDataBuilder()
            .with_enterprise_id("ent_sort_closed")
            .with_status(ConversationStatus.CLOSED)
            .with_title("newest_update")
            .with_updated_at(now - timedelta(minutes=5))
            .build()
        )
        await repo.create(
            ConversationDataBuilder()
            .with_enterprise_id("ent_sort_closed")
            .with_status(ConversationStatus.CLOSED)
            .with_title("middle_update")
            .with_updated_at(now - timedelta(hours=1))
            .build()
        )

        result, _ = await repo.get_by_enterprise(
            "ent_sort_closed", status=ConversationStatus.CLOSED.value
        )

        assert_that(result[0]["title"], equal_to("newest_update"))
        assert_that(result[1]["title"], equal_to("middle_update"))
        assert_that(result[2]["title"], equal_to("oldest_update"))

    @staticmethod
    async def _seed_scoped_enterprise(repo: ConversationRepository, enterprise_id: str):
        """Three conversations: mine, a colleague's, and an unassigned one."""
        await repo.create(
            ConversationDataBuilder()
            .with_enterprise_id(enterprise_id)
            .with_title("mine")
            .with_assigned_employee_id("emp_me")
            .build()
        )
        await repo.create(
            ConversationDataBuilder()
            .with_enterprise_id(enterprise_id)
            .with_title("theirs")
            .with_assigned_employee_id("emp_other")
            .build()
        )
        await repo.create(
            ConversationDataBuilder()
            .with_enterprise_id(enterprise_id)
            .with_title("unassigned")
            .build()
        )

    @pytest.mark.asyncio
    async def test_given_mine_scope_when_get_by_enterprise_then_returns_only_own_conversations(
        self, test_db
    ):
        repo = ConversationRepository(test_db)
        await self._seed_scoped_enterprise(repo, "ent_scope_mine")

        result, total = await repo.get_by_enterprise(
            "ent_scope_mine",
            scope=ConversationScope.MINE.value,
            employee_id="emp_me",
        )

        assert_that(total, equal_to(1))
        assert_that(result[0]["title"], equal_to("mine"))

    @pytest.mark.asyncio
    async def test_given_mine_or_unassigned_scope_when_get_by_enterprise_then_excludes_other_agents(
        self, test_db
    ):
        repo = ConversationRepository(test_db)
        await self._seed_scoped_enterprise(repo, "ent_scope_queue")

        result, total = await repo.get_by_enterprise(
            "ent_scope_queue",
            scope=ConversationScope.MINE_OR_UNASSIGNED.value,
            employee_id="emp_me",
        )

        assert_that(total, equal_to(2))
        assert_that(
            sorted(item["title"] for item in result),
            equal_to(["mine", "unassigned"]),
        )

    @pytest.mark.asyncio
    async def test_given_all_scope_when_get_by_enterprise_then_returns_every_conversation(
        self, test_db
    ):
        repo = ConversationRepository(test_db)
        await self._seed_scoped_enterprise(repo, "ent_scope_all")

        _, total = await repo.get_by_enterprise(
            "ent_scope_all",
            scope=ConversationScope.ALL.value,
            employee_id="emp_me",
        )

        assert_that(total, equal_to(3))

    @pytest.mark.asyncio
    async def test_given_scope_and_customer_mode_when_get_by_enterprise_then_applies_both_filters(
        self, test_db
    ):
        repo = ConversationRepository(test_db)
        await self._seed_scoped_enterprise(repo, "ent_scope_mode")
        internal = (
            ConversationDataBuilder().with_enterprise_id("ent_scope_mode").build()
        )
        internal["mode"] = "internal"
        internal["title"] = "internal_mine"
        internal["assigned_employee_id"] = "emp_me"
        await repo.create(internal)

        result, total = await repo.get_by_enterprise(
            "ent_scope_mode",
            mode="customer",
            scope=ConversationScope.MINE.value,
            employee_id="emp_me",
        )

        assert_that(total, equal_to(1))
        assert_that(result[0]["title"], equal_to("mine"))

    @pytest.mark.asyncio
    async def test_given_existing_conversation_when_update_last_user_message_at_then_persists_timestamp(
        self, test_db
    ):
        repo = ConversationRepository(test_db)
        created = await repo.create(ConversationDataBuilder().build())
        timestamp = datetime(2026, 1, 15, 12, 0, 0, tzinfo=UTC)

        await repo.update_last_user_message_at(created["id"], timestamp)

        result = await repo.get_by_id(created["id"])
        assert_that(result, is_not(none()))
        # Motor strips tzinfo on retrieval — compare as naive UTC
        assert_that(
            result["last_user_message_at"].replace(tzinfo=None),
            equal_to(timestamp.replace(tzinfo=None)),
        )
