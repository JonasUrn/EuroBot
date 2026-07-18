import pytest
from hamcrest import assert_that, equal_to, has_key, is_, is_not, none

from app.api.user.repository import UserRepository
from tests.user.steps import UserDataBuilder


class TestUserRepository:
    @pytest.mark.asyncio
    async def test_given_valid_user_data_when_creating_then_stores_and_returns_with_id(
        self, test_db
    ):
        # Given
        repo = UserRepository(test_db)
        user_data = UserDataBuilder().with_email("create@example.com").build()

        # When
        result = await repo.create(user_data)

        # Then
        assert_that(result, has_key("id"))
        assert_that(result["email"], equal_to("create@example.com"))

    @pytest.mark.asyncio
    async def test_given_existing_user_when_get_by_id_then_returns_user(self, test_db):
        # Given
        repo = UserRepository(test_db)
        user_data = UserDataBuilder().with_email("getbyid@example.com").build()
        created = await repo.create(user_data)

        # When
        result = await repo.get_by_id(created["id"])

        # Then
        assert_that(result, is_not(none()))
        assert_that(result["email"], equal_to("getbyid@example.com"))

    @pytest.mark.asyncio
    async def test_given_nonexistent_id_when_get_by_id_then_returns_none(self, test_db):
        # Given
        repo = UserRepository(test_db)

        # When
        result = await repo.get_by_id("507f1f77bcf86cd799439011")

        # Then
        assert_that(result, is_(none()))

    @pytest.mark.asyncio
    async def test_given_existing_user_when_get_by_email_then_returns_user(
        self, test_db
    ):
        # Given
        repo = UserRepository(test_db)
        user_data = UserDataBuilder().with_email("getbyemail@example.com").build()
        await repo.create(user_data)

        # When
        result = await repo.get_by_email("getbyemail@example.com")

        # Then
        assert_that(result, is_not(none()))
        assert_that(result["email"], equal_to("getbyemail@example.com"))

    @pytest.mark.asyncio
    async def test_given_existing_user_when_update_then_modifies_document(
        self, test_db
    ):
        # Given
        repo = UserRepository(test_db)
        user_data = UserDataBuilder().with_email("update@example.com").build()
        created = await repo.create(user_data)

        # When
        result = await repo.update(created["id"], {"email": "updated@example.com"})

        # Then
        assert_that(result["email"], equal_to("updated@example.com"))

    @pytest.mark.asyncio
    async def test_given_existing_user_when_delete_then_removes_document(self, test_db):
        # Given
        repo = UserRepository(test_db)
        user_data = UserDataBuilder().with_email("delete@example.com").build()
        created = await repo.create(user_data)

        # When
        deleted = await repo.delete(created["id"])
        result = await repo.get_by_id(created["id"])

        # Then
        assert_that(deleted, is_(True))
        assert_that(result, is_(none()))
