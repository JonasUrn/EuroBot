from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from hamcrest import assert_that, equal_to, is_, is_not, none

from app.api.enterprise.models import EnterpriseCreate
from app.api.enterprise.service import EnterpriseService
from app.api.user.models import UserResponse, UserRole, UserStatus


def _make_owner_response():
    return UserResponse(
        id="owner_id",
        email="test@corp.com",
        role=UserRole.OWNER,
        status=UserStatus.ACTIVE,
        enterprise_id="enterprise_id",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )


def _make_enterprise_service(
    mock_repo, mock_user_service, mock_org_settings_service=None
):
    mock_repo.count_active_companies = AsyncMock(return_value=0)
    if mock_org_settings_service is None:
        mock_org_settings_service = MagicMock()
        mock_org_settings_service.create = AsyncMock(return_value=None)
    return EnterpriseService(mock_repo, mock_user_service, mock_org_settings_service)


class TestEnterpriseService:
    @pytest.mark.asyncio
    async def test_given_valid_data_when_creating_then_creates_owner_user(self):
        mock_repo = MagicMock()
        mock_repo.get_by_name = AsyncMock(return_value=None)
        mock_repo.create = AsyncMock(
            return_value={
                "id": "enterprise_id",
                "name": "Test Corp",
                "email": "test@corp.com",
                "owner_id": "",
                "created_at": datetime.now(UTC),
            }
        )
        mock_repo.update = AsyncMock()

        mock_user_service = MagicMock()
        mock_user_service.get_by_email = AsyncMock(return_value=None)
        mock_user_service.create_owner = AsyncMock(return_value=_make_owner_response())

        service = _make_enterprise_service(mock_repo, mock_user_service)
        enterprise_data = EnterpriseCreate(
            name="Test Corp",
            email="test@corp.com",
            password="testpassword",
            privacy_accepted=True,
        )

        await service.create(enterprise_data)

        mock_user_service.create_owner.assert_called_once()

    @pytest.mark.asyncio
    async def test_given_valid_data_when_creating_then_sets_owner_id(self):
        mock_repo = MagicMock()
        mock_repo.get_by_name = AsyncMock(return_value=None)
        mock_repo.create = AsyncMock(
            return_value={
                "id": "enterprise_id",
                "name": "Test Corp",
                "email": "test@corp.com",
                "owner_id": "",
                "created_at": datetime.now(UTC),
            }
        )
        mock_repo.update = AsyncMock()

        mock_user_service = MagicMock()
        mock_user_service.get_by_email = AsyncMock(return_value=None)
        mock_user_service.create_owner = AsyncMock(return_value=_make_owner_response())

        service = _make_enterprise_service(mock_repo, mock_user_service)
        enterprise_data = EnterpriseCreate(
            name="Test Corp",
            email="test@corp.com",
            password="testpassword",
            privacy_accepted=True,
        )

        result = await service.create(enterprise_data)

        mock_repo.update.assert_called_once_with(
            "enterprise_id", {"owner_id": "owner_id"}
        )
        assert_that(result.owner_id, equal_to("owner_id"))

    @pytest.mark.asyncio
    async def test_given_valid_data_when_creating_then_creates_org_settings(self):
        mock_repo = MagicMock()
        mock_repo.get_by_name = AsyncMock(return_value=None)
        mock_repo.create = AsyncMock(
            return_value={
                "id": "enterprise_id",
                "name": "Test Corp",
                "email": "test@corp.com",
                "owner_id": "",
                "created_at": datetime.now(UTC),
            }
        )
        mock_repo.update = AsyncMock()

        mock_user_service = MagicMock()
        mock_user_service.get_by_email = AsyncMock(return_value=None)
        mock_user_service.create_owner = AsyncMock(return_value=_make_owner_response())

        mock_org_settings_service = MagicMock()
        mock_org_settings_service.create = AsyncMock(return_value=None)

        service = _make_enterprise_service(
            mock_repo, mock_user_service, mock_org_settings_service
        )
        enterprise_data = EnterpriseCreate(
            name="Test Corp",
            email="test@corp.com",
            password="testpassword",
            privacy_accepted=True,
        )

        await service.create(enterprise_data)

        mock_org_settings_service.create.assert_called_once()
        call_kwargs = mock_org_settings_service.create.call_args.kwargs
        assert_that(call_kwargs["enterprise_id"], equal_to("enterprise_id"))
        assert_that(call_kwargs["title"], equal_to("Test Corp"))

    @pytest.mark.asyncio
    async def test_given_duplicate_name_when_creating_then_raises_409(self):
        mock_repo = MagicMock()
        mock_repo.get_by_name = AsyncMock(
            return_value={"id": "existing_id", "name": "Existing Corp"}
        )

        mock_user_service = MagicMock()

        service = _make_enterprise_service(mock_repo, mock_user_service)
        enterprise_data = EnterpriseCreate(
            name="Existing Corp",
            email="new@corp.com",
            password="testpassword",
            privacy_accepted=True,
        )

        with pytest.raises(HTTPException) as exc_info:
            await service.create(enterprise_data)

        assert_that(exc_info.value.status_code, equal_to(409))
        assert_that(exc_info.value.detail, equal_to("Enterprise name already exists"))

    @pytest.mark.asyncio
    async def test_given_duplicate_email_when_creating_then_raises_409(self):
        mock_repo = MagicMock()
        mock_repo.get_by_name = AsyncMock(return_value=None)

        mock_user_service = MagicMock()
        mock_user_service.get_by_email = AsyncMock(
            return_value=UserResponse(
                id="existing_user_id",
                email="existing@corp.com",
                role=UserRole.USER,
                status=UserStatus.ACTIVE,
                enterprise_id="some_enterprise",
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )

        service = _make_enterprise_service(mock_repo, mock_user_service)
        enterprise_data = EnterpriseCreate(
            name="New Corp",
            email="existing@corp.com",
            password="testpassword",
            privacy_accepted=True,
        )

        with pytest.raises(HTTPException) as exc_info:
            await service.create(enterprise_data)

        assert_that(exc_info.value.status_code, equal_to(409))
        assert_that(exc_info.value.detail, equal_to("Email already exists"))

    @pytest.mark.asyncio
    async def test_given_user_creation_fails_when_creating_then_rollback_enterprise(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_name = AsyncMock(return_value=None)
        mock_repo.create = AsyncMock(
            return_value={
                "id": "enterprise_id",
                "name": "Test Corp",
                "email": "test@corp.com",
                "owner_id": "",
                "created_at": datetime.now(UTC),
            }
        )
        mock_repo.delete = AsyncMock()

        mock_user_service = MagicMock()
        mock_user_service.get_by_email = AsyncMock(return_value=None)
        mock_user_service.create_owner = AsyncMock(
            side_effect=Exception("User creation failed")
        )

        service = _make_enterprise_service(mock_repo, mock_user_service)
        enterprise_data = EnterpriseCreate(
            name="Test Corp",
            email="test@corp.com",
            password="testpassword",
            privacy_accepted=True,
        )

        with pytest.raises(Exception):  # noqa: B017
            await service.create(enterprise_data)

        mock_repo.delete.assert_called_once_with("enterprise_id")

    @pytest.mark.asyncio
    async def test_given_settings_creation_fails_when_creating_then_rollback_enterprise(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_name = AsyncMock(return_value=None)
        mock_repo.create = AsyncMock(
            return_value={
                "id": "enterprise_id",
                "name": "Test Corp",
                "email": "test@corp.com",
                "owner_id": "",
                "created_at": datetime.now(UTC),
            }
        )
        mock_repo.delete = AsyncMock()

        mock_user_service = MagicMock()
        mock_user_service.get_by_email = AsyncMock(return_value=None)
        mock_user_service.create_owner = AsyncMock(return_value=_make_owner_response())

        mock_org_settings_service = MagicMock()
        mock_org_settings_service.create = AsyncMock(
            side_effect=Exception("Settings creation failed")
        )

        service = _make_enterprise_service(
            mock_repo, mock_user_service, mock_org_settings_service
        )
        enterprise_data = EnterpriseCreate(
            name="Test Corp",
            email="test@corp.com",
            password="testpassword",
            privacy_accepted=True,
        )

        with pytest.raises(Exception):  # noqa: B017
            await service.create(enterprise_data)

        mock_repo.delete.assert_called_once_with("enterprise_id")

    @pytest.mark.asyncio
    async def test_given_existing_enterprise_when_get_by_id_then_returns_response(self):
        mock_repo = MagicMock()
        mock_repo.get_by_id = AsyncMock(
            return_value={
                "id": "enterprise_id",
                "name": "Test Corp",
                "email": "test@corp.com",
                "owner_id": "owner_id",
                "created_at": datetime.now(UTC),
            }
        )

        mock_user_service = MagicMock()

        service = _make_enterprise_service(mock_repo, mock_user_service)

        result = await service.get_by_id("enterprise_id")

        assert_that(result, is_not(none()))
        assert_that(result.id, equal_to("enterprise_id"))
        assert_that(result.name, equal_to("Test Corp"))

    @pytest.mark.asyncio
    async def test_given_nonexistent_enterprise_when_get_by_id_then_returns_none(self):
        mock_repo = MagicMock()
        mock_repo.get_by_id = AsyncMock(return_value=None)

        mock_user_service = MagicMock()

        service = _make_enterprise_service(mock_repo, mock_user_service)

        result = await service.get_by_id("nonexistent_id")

        assert_that(result, is_(none()))
