import pytest
from hamcrest import assert_that, equal_to, has_key, has_length, is_, is_not, none

from app.api.conversation_knowledge.repository import ConversationKnowledgeRepository
from tests.conversation_knowledge.steps import ConversationKnowledgeDataBuilder


class TestConversationKnowledgeRepository:
    @pytest.mark.asyncio
    async def test_given_multiple_entries_when_get_by_enterprise_then_returns_only_matching_enterprise(
        self, test_db
    ):
        repo = ConversationKnowledgeRepository(test_db)
        enterprise_id = "ent_get_all"
        await repo.create(
            ConversationKnowledgeDataBuilder()
            .with_enterprise_id(enterprise_id)
            .with_conversation_id("conv_1")
            .build()
        )
        await repo.create(
            ConversationKnowledgeDataBuilder()
            .with_enterprise_id(enterprise_id)
            .with_conversation_id("conv_2")
            .build()
        )
        await repo.create(
            ConversationKnowledgeDataBuilder()
            .with_enterprise_id("other_enterprise")
            .with_conversation_id("conv_3")
            .build()
        )

        items, total = await repo.get_by_enterprise(enterprise_id)

        assert_that(total, equal_to(2))
        assert_that(items, has_length(2))
        assert_that(items[0], has_key("id"))
        assert_that(items[0], is_not(has_key("_id")))

    @pytest.mark.asyncio
    async def test_given_existing_entry_when_get_by_conversation_id_then_returns_item_with_id_field(
        self, test_db
    ):
        repo = ConversationKnowledgeRepository(test_db)
        await repo.create(
            ConversationKnowledgeDataBuilder()
            .with_enterprise_id("ent_find")
            .with_conversation_id("conv_find")
            .build()
        )

        result = await repo.get_by_conversation_id("conv_find", "ent_find")

        assert_that(result, is_not(none()))
        assert_that(result, has_key("id"))
        assert_that(result, is_not(has_key("_id")))
        assert_that(result["conversation_id"], equal_to("conv_find"))

    @pytest.mark.asyncio
    async def test_given_nonexistent_conversation_id_when_get_by_conversation_id_then_returns_none(
        self, test_db
    ):
        repo = ConversationKnowledgeRepository(test_db)

        result = await repo.get_by_conversation_id("missing_conv", "ent_missing")

        assert_that(result, is_(none()))

    @pytest.mark.asyncio
    async def test_given_multiple_entries_when_delete_by_enterprise_then_removes_only_matching_entries(
        self, test_db
    ):
        repo = ConversationKnowledgeRepository(test_db)
        enterprise_id = "ent_delete"
        await repo.create(
            ConversationKnowledgeDataBuilder()
            .with_enterprise_id(enterprise_id)
            .with_conversation_id("conv_del_1")
            .build()
        )
        await repo.create(
            ConversationKnowledgeDataBuilder()
            .with_enterprise_id(enterprise_id)
            .with_conversation_id("conv_del_2")
            .build()
        )
        await repo.create(
            ConversationKnowledgeDataBuilder()
            .with_enterprise_id("other_enterprise")
            .with_conversation_id("conv_del_3")
            .build()
        )

        deleted_count = await repo.delete_by_enterprise(enterprise_id)

        assert_that(deleted_count, equal_to(2))
        remaining, total = await repo.get_by_enterprise(enterprise_id)
        assert_that(total, equal_to(0))
        assert_that(remaining, has_length(0))

    @pytest.mark.asyncio
    async def test_given_entry_when_created_then_stores_and_returns_with_id(
        self, test_db
    ):
        repo = ConversationKnowledgeRepository(test_db)
        data = (
            ConversationKnowledgeDataBuilder()
            .with_enterprise_id("ent_create")
            .with_conversation_id("conv_create")
            .build()
        )

        result = await repo.create(data)

        assert_that(result, has_key("id"))
        assert_that(result["conversation_id"], equal_to("conv_create"))
        assert_that(result["enterprise_id"], equal_to("ent_create"))
