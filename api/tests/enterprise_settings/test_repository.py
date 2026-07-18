import pytest
from hamcrest import assert_that, equal_to, has_key, is_, is_not, none

from app.api.enterprise_settings.repository import OrgSettingsRepository
from tests.enterprise_settings.steps import OrgSettingsDataBuilder


class TestOrgSettingsRepository:
    @pytest.mark.asyncio
    async def test_given_valid_data_when_creating_then_stores_and_returns_with_id(
        self, test_db
    ):
        # Given
        repo = OrgSettingsRepository(test_db)
        data = OrgSettingsDataBuilder().with_title("Acme Corp").build()

        # When
        result = await repo.create(data)

        # Then
        assert_that(result, has_key("id"))
        assert_that(result["title"], equal_to("Acme Corp"))
        assert_that(result["enterprise_id"], equal_to("test_enterprise_id"))

    @pytest.mark.asyncio
    async def test_given_existing_settings_when_get_by_enterprise_id_then_returns_doc(
        self, test_db
    ):
        # Given
        repo = OrgSettingsRepository(test_db)
        data = OrgSettingsDataBuilder().with_enterprise_id("ent_123").build()
        await repo.create(data)

        # When
        result = await repo.get_by_enterprise_id("ent_123")

        # Then
        assert_that(result, is_not(none()))
        assert_that(result["enterprise_id"], equal_to("ent_123"))

    @pytest.mark.asyncio
    async def test_given_nonexistent_enterprise_id_when_get_by_enterprise_id_then_returns_none(
        self, test_db
    ):
        # Given
        repo = OrgSettingsRepository(test_db)

        # When
        result = await repo.get_by_enterprise_id("does_not_exist")

        # Then
        assert_that(result, is_(none()))

    @pytest.mark.asyncio
    async def test_given_existing_settings_when_updating_title_then_persists_change(
        self, test_db
    ):
        # Given
        repo = OrgSettingsRepository(test_db)
        data = OrgSettingsDataBuilder().with_title("Old Title").build()
        created = await repo.create(data)

        # When
        updated = await repo.update(created["id"], {"title": "New Title"})

        # Then
        assert_that(updated["title"], equal_to("New Title"))
        assert_that(updated["enterprise_id"], equal_to(created["enterprise_id"]))
