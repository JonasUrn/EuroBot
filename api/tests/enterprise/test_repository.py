import pytest
from hamcrest import assert_that, equal_to, has_key, is_, is_not, none

from app.api.enterprise.repository import EnterpriseRepository
from tests.enterprise.steps import EnterpriseDataBuilder


class TestEnterpriseRepository:
    @pytest.mark.asyncio
    async def test_given_valid_enterprise_data_when_creating_then_stores_and_returns_with_id(
        self, test_db
    ):
        # Given
        repo = EnterpriseRepository(test_db)
        enterprise_data = EnterpriseDataBuilder().with_name("Test Corp").build()

        # When
        result = await repo.create(enterprise_data)

        # Then
        assert_that(result, has_key("id"))
        assert_that(result["name"], equal_to("Test Corp"))

    @pytest.mark.asyncio
    async def test_given_existing_enterprise_when_get_by_id_then_returns_enterprise(
        self, test_db
    ):
        # Given
        repo = EnterpriseRepository(test_db)
        enterprise_data = EnterpriseDataBuilder().with_name("Get By Id Corp").build()
        created = await repo.create(enterprise_data)

        # When
        result = await repo.get_by_id(created["id"])

        # Then
        assert_that(result, is_not(none()))
        assert_that(result["name"], equal_to("Get By Id Corp"))

    @pytest.mark.asyncio
    async def test_given_nonexistent_id_when_get_by_id_then_returns_none(self, test_db):
        # Given
        repo = EnterpriseRepository(test_db)

        # When
        result = await repo.get_by_id("507f1f77bcf86cd799439011")

        # Then
        assert_that(result, is_(none()))

    @pytest.mark.asyncio
    async def test_given_existing_enterprise_when_get_by_name_then_returns_enterprise(
        self, test_db
    ):
        # Given
        repo = EnterpriseRepository(test_db)
        enterprise_data = EnterpriseDataBuilder().with_name("Unique Name Corp").build()
        await repo.create(enterprise_data)

        # When
        result = await repo.get_by_name("Unique Name Corp")

        # Then
        assert_that(result, is_not(none()))
        assert_that(result["name"], equal_to("Unique Name Corp"))

    @pytest.mark.asyncio
    async def test_given_existing_enterprise_when_get_by_email_then_returns_enterprise(
        self, test_db
    ):
        # Given
        repo = EnterpriseRepository(test_db)
        enterprise_data = EnterpriseDataBuilder().with_email("unique@corp.com").build()
        await repo.create(enterprise_data)

        # When
        result = await repo.get_by_email("unique@corp.com")

        # Then
        assert_that(result, is_not(none()))
        assert_that(result["email"], equal_to("unique@corp.com"))
