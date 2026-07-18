from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from hamcrest import assert_that, equal_to, is_not, none

from app.api.enterprise_settings.models import OrgSettingsPatch
from app.api.enterprise_settings.service import OrgSettingsService
from app.api.user.models import UserRole


def _make_settings_doc(enterprise_id="ent_123", title="Test Org"):
    return {"id": "settings_id", "enterprise_id": enterprise_id, "title": title}


def _make_service(mock_repo: MagicMock) -> OrgSettingsService:
    mock_encryption = MagicMock()
    return OrgSettingsService(mock_repo, mock_encryption)


class TestOrgSettingsService:
    @pytest.mark.asyncio
    async def test_given_no_existing_settings_when_creating_then_returns_response(self):
        # Given
        mock_repo = MagicMock()
        mock_repo.get_by_enterprise_id = AsyncMock(return_value=None)
        mock_repo.create = AsyncMock(return_value=_make_settings_doc(title="Acme"))

        service = _make_service(mock_repo)

        # When
        result = await service.create("ent_123", "Acme")

        # Then
        assert_that(result, is_not(none()))
        assert_that(result.title, equal_to("Acme"))
        assert_that(result.enterprise_id, equal_to("ent_123"))
        assert_that(result.allow_anonymous_reference_docs, equal_to(False))
        assert_that(result.allow_logged_in_reference_docs, equal_to(False))
        assert_that(result.allow_reference_highlights, equal_to(False))

    @pytest.mark.asyncio
    async def test_given_existing_settings_when_creating_then_raises_409(self):
        # Given
        mock_repo = MagicMock()
        mock_repo.get_by_enterprise_id = AsyncMock(return_value=_make_settings_doc())

        service = _make_service(mock_repo)

        # When / Then
        with pytest.raises(HTTPException) as exc_info:
            await service.create("ent_123", "Acme")

        assert_that(exc_info.value.status_code, equal_to(409))
        assert_that(
            exc_info.value.detail, equal_to("Organization settings already exist")
        )

    @pytest.mark.asyncio
    async def test_given_existing_settings_when_get_by_enterprise_id_then_returns_response(
        self,
    ):
        # Given
        mock_repo = MagicMock()
        mock_repo.get_by_enterprise_id = AsyncMock(
            return_value=_make_settings_doc(title="My Org")
        )

        service = _make_service(mock_repo)

        # When
        result = await service.get_by_enterprise_id("ent_123")

        # Then
        assert_that(result, is_not(none()))
        assert_that(result.title, equal_to("My Org"))

    @pytest.mark.asyncio
    async def test_given_no_settings_when_get_by_enterprise_id_then_raises_404(self):
        # Given
        mock_repo = MagicMock()
        mock_repo.get_by_enterprise_id = AsyncMock(return_value=None)

        service = _make_service(mock_repo)

        # When / Then
        with pytest.raises(HTTPException) as exc_info:
            await service.get_by_enterprise_id("ent_123")

        assert_that(exc_info.value.status_code, equal_to(404))
        assert_that(exc_info.value.detail, equal_to("Organization settings not found"))

    @pytest.mark.asyncio
    async def test_given_flags_when_updating_settings_then_persists_reference_doc_visibility(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_enterprise_id = AsyncMock(
            return_value=_make_settings_doc(title="Old Title")
        )
        mock_repo.update = AsyncMock(
            return_value={
                **_make_settings_doc(title="Old Title"),
                "allow_anonymous_reference_docs": True,
                "allow_logged_in_reference_docs": True,
                "allow_reference_highlights": True,
            }
        )
        service = _make_service(mock_repo)

        result = await service.update_settings(
            "ent_123",
            OrgSettingsPatch(
                allow_anonymous_reference_docs=True,
                allow_logged_in_reference_docs=True,
                allow_reference_highlights=True,
            ),
        )

        assert_that(result.allow_anonymous_reference_docs, equal_to(True))
        assert_that(result.allow_logged_in_reference_docs, equal_to(True))
        assert_that(result.allow_reference_highlights, equal_to(True))
        mock_repo.update.assert_called_once_with(
            "settings_id",
            {
                "allow_anonymous_reference_docs": True,
                "allow_logged_in_reference_docs": True,
                "allow_reference_highlights": True,
            },
        )

    @pytest.mark.asyncio
    async def test_given_reference_docs_disabled_when_enabling_highlights_then_forces_highlights_off(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_enterprise_id = AsyncMock(
            return_value={
                **_make_settings_doc(title="Old Title"),
                "allow_anonymous_reference_docs": False,
                "allow_logged_in_reference_docs": False,
                "allow_reference_highlights": False,
            }
        )
        mock_repo.update = AsyncMock(
            return_value={
                **_make_settings_doc(title="Old Title"),
                "allow_anonymous_reference_docs": False,
                "allow_logged_in_reference_docs": False,
                "allow_reference_highlights": False,
            }
        )
        service = _make_service(mock_repo)

        result = await service.update_settings(
            "ent_123",
            OrgSettingsPatch(allow_reference_highlights=True),
        )

        assert_that(result.allow_reference_highlights, equal_to(False))
        mock_repo.update.assert_called_once_with(
            "settings_id",
            {"allow_reference_highlights": False},
        )

    @pytest.mark.asyncio
    async def test_given_role_and_flags_when_checking_visibility_then_returns_expected_value(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_enterprise_id = AsyncMock(
            return_value={
                **_make_settings_doc(),
                "allow_anonymous_reference_docs": False,
                "allow_logged_in_reference_docs": True,
                "allow_reference_highlights": True,
            }
        )
        service = _make_service(mock_repo)

        anon_allowed = await service.can_role_view_reference_docs(
            "ent_123", UserRole.ANONYMOUS
        )
        user_allowed = await service.can_role_view_reference_docs(
            "ent_123", UserRole.USER
        )

        assert_that(anon_allowed, equal_to(False))
        assert_that(user_allowed, equal_to(True))

    @pytest.mark.asyncio
    async def test_given_role_and_flags_when_checking_highlights_then_requires_reference_docs(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_enterprise_id = AsyncMock(
            return_value={
                **_make_settings_doc(),
                "allow_anonymous_reference_docs": False,
                "allow_logged_in_reference_docs": True,
                "allow_reference_highlights": True,
            }
        )
        service = _make_service(mock_repo)

        anon_allowed = await service.can_role_view_reference_highlights(
            "ent_123", UserRole.ANONYMOUS
        )
        user_allowed = await service.can_role_view_reference_highlights(
            "ent_123", UserRole.USER
        )

        assert_that(anon_allowed, equal_to(False))
        assert_that(user_allowed, equal_to(True))

    @pytest.mark.asyncio
    async def test_given_existing_settings_when_updating_title_then_returns_updated_response(
        self,
    ):
        # Given
        mock_repo = MagicMock()
        mock_repo.get_by_enterprise_id = AsyncMock(
            return_value=_make_settings_doc(title="Old Title")
        )
        mock_repo.update = AsyncMock(return_value=_make_settings_doc(title="New Title"))

        service = _make_service(mock_repo)

        # When
        result = await service.update_settings(
            "ent_123", OrgSettingsPatch(title="New Title")
        )

        # Then
        assert_that(result.title, equal_to("New Title"))
        mock_repo.update.assert_called_once_with("settings_id", {"title": "New Title"})

    @pytest.mark.asyncio
    async def test_given_no_settings_when_updating_title_then_raises_404(self):
        # Given
        mock_repo = MagicMock()
        mock_repo.get_by_enterprise_id = AsyncMock(return_value=None)

        service = _make_service(mock_repo)

        # When / Then
        with pytest.raises(HTTPException) as exc_info:
            await service.update_settings(
                "ent_123", OrgSettingsPatch(title="New Title")
            )

        assert_that(exc_info.value.status_code, equal_to(404))
        assert_that(exc_info.value.detail, equal_to("Organization settings not found"))
