import pytest
from hamcrest import assert_that, equal_to, has_key, has_length, is_not, none

from app.api.conversation.chat_message_repository import ChatMessageRepository
from tests.conversation.steps import ChatMessageDataBuilder


class TestChatMessageRepository:
    @pytest.mark.asyncio
    async def test_given_valid_message_data_when_creating_then_stores_and_returns_with_id(
        self, test_db
    ):
        repo = ChatMessageRepository(test_db)
        message_data = ChatMessageDataBuilder().with_content("Hello").build()

        result = await repo.create(message_data)

        assert_that(result, has_key("id"))
        assert_that(result["content"], equal_to("Hello"))

    @pytest.mark.asyncio
    async def test_given_existing_message_when_get_by_id_then_returns_message(
        self, test_db
    ):
        repo = ChatMessageRepository(test_db)
        message_data = ChatMessageDataBuilder().with_content("Test content").build()
        created = await repo.create(message_data)

        result = await repo.get_by_id(created["id"])

        assert_that(result, is_not(none()))
        assert_that(result["content"], equal_to("Test content"))

    @pytest.mark.asyncio
    async def test_given_multiple_messages_when_get_by_conversation_then_returns_sorted_list(
        self, test_db
    ):
        repo = ChatMessageRepository(test_db)
        await repo.create(
            ChatMessageDataBuilder()
            .with_conversation_id("conv_1")
            .with_content("First")
            .build()
        )
        await repo.create(
            ChatMessageDataBuilder()
            .with_conversation_id("conv_1")
            .with_content("Second")
            .build()
        )
        await repo.create(
            ChatMessageDataBuilder()
            .with_conversation_id("conv_2")
            .with_content("Other")
            .build()
        )

        result, total = await repo.get_by_conversation("conv_1")

        assert_that(result, has_length(2))
        assert_that(total, equal_to(2))

    @pytest.mark.asyncio
    async def test_given_messages_when_get_recent_for_context_then_returns_last_n_in_order(
        self, test_db
    ):
        repo = ChatMessageRepository(test_db)
        for i in range(5):
            await repo.create(
                ChatMessageDataBuilder()
                .with_conversation_id("conv_context")
                .with_content(f"Message {i}")
                .build()
            )

        result = await repo.get_recent_for_context("conv_context", limit=3)

        assert_that(result, has_length(3))
        assert_that(result[0]["content"], equal_to("Message 2"))
        assert_that(result[2]["content"], equal_to("Message 4"))

    @pytest.mark.asyncio
    async def test_given_messages_when_delete_by_conversation_then_removes_all(
        self, test_db
    ):
        repo = ChatMessageRepository(test_db)
        await repo.create(
            ChatMessageDataBuilder().with_conversation_id("conv_del").build()
        )
        await repo.create(
            ChatMessageDataBuilder().with_conversation_id("conv_del").build()
        )

        deleted_count = await repo.delete_by_conversation("conv_del")
        remaining, total = await repo.get_by_conversation("conv_del")

        assert_that(deleted_count, equal_to(2))
        assert_that(total, equal_to(0))

    @pytest.mark.asyncio
    async def test_given_messages_when_count_by_conversation_then_returns_correct_count(
        self, test_db
    ):
        repo = ChatMessageRepository(test_db)
        await repo.create(
            ChatMessageDataBuilder().with_conversation_id("conv_count").build()
        )
        await repo.create(
            ChatMessageDataBuilder().with_conversation_id("conv_count").build()
        )
        await repo.create(
            ChatMessageDataBuilder().with_conversation_id("conv_count").build()
        )

        count = await repo.count_by_conversation("conv_count")

        assert_that(count, equal_to(3))

    @pytest.mark.asyncio
    async def test_given_messages_when_paginating_then_returns_correct_page(
        self, test_db
    ):
        repo = ChatMessageRepository(test_db)
        for i in range(10):
            await repo.create(
                ChatMessageDataBuilder()
                .with_conversation_id("conv_page")
                .with_content(f"Msg {i}")
                .build()
            )

        result, total = await repo.get_by_conversation("conv_page", skip=3, limit=3)

        assert_that(result, has_length(3))
        assert_that(total, equal_to(10))
