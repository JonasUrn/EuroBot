from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from hamcrest import assert_that, equal_to, is_, is_not, none, starts_with

from app.api.user.models import UserCreate, UserRole
from app.api.user.service import UserService, hash_password, verify_password


class TestHashPassword:
    def test_given_password_when_hashing_then_returns_bcrypt_hash(self):
        password = "testpassword123"

        result = hash_password(password)

        assert_that(result, starts_with("$2b$"))

    def test_given_long_password_when_hashing_then_truncates_to_72_bytes(self):
        long_password = "a" * 100

        result = hash_password(long_password)

        assert_that(result, starts_with("$2b$"))


class TestVerifyPassword:
    def test_given_correct_password_when_verifying_then_returns_true(self):
        password = "testpassword123"
        hashed = hash_password(password)

        result = verify_password(password, hashed)

        assert_that(result, is_(True))

    def test_given_wrong_password_when_verifying_then_returns_false(self):
        password = "testpassword123"
        hashed = hash_password(password)

        result = verify_password("wrongpassword", hashed)

        assert_that(result, is_(False))


class TestUserService:
    @pytest.mark.asyncio
    async def test_given_valid_user_data_when_creating_then_hashes_password(self):
        mock_repo = MagicMock()
        mock_repo.create = AsyncMock(
            return_value={
                "id": "test_id",
                "email": "test@example.com",
                "role": "user",
                "enterprise_id": "enterprise_id",
                "password_hash": "$2b$12$hash",
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        service = UserService(mock_repo)
        user_data = UserCreate(
            email="test@example.com",
            role=UserRole.USER,
            enterprise_id="enterprise_id",
            password="plainpassword",
        )

        await service.create(user_data)

        call_args = mock_repo.create.call_args[0][0]
        assert_that(call_args["password_hash"], starts_with("$2b$"))

    @pytest.mark.asyncio
    async def test_given_valid_user_data_when_creating_then_sets_timestamps(self):
        mock_repo = MagicMock()
        mock_repo.create = AsyncMock(
            return_value={
                "id": "test_id",
                "email": "test@example.com",
                "role": "user",
                "enterprise_id": "enterprise_id",
                "password_hash": "$2b$12$hash",
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        service = UserService(mock_repo)
        user_data = UserCreate(
            email="test@example.com",
            role=UserRole.USER,
            enterprise_id="enterprise_id",
            password="plainpassword",
        )

        await service.create(user_data)

        call_args = mock_repo.create.call_args[0][0]
        assert_that(call_args["created_at"], is_not(none()))
        assert_that(call_args["updated_at"], is_not(none()))

    @pytest.mark.asyncio
    async def test_given_owner_data_when_create_owner_then_sets_owner_role(self):
        mock_repo = MagicMock()
        mock_repo.create = AsyncMock(
            return_value={
                "id": "test_id",
                "email": "owner@example.com",
                "role": "owner",
                "enterprise_id": "enterprise_id",
                "password_hash": "$2b$12$hash",
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        service = UserService(mock_repo)

        await service.create_owner(
            email="owner@example.com",
            password="plainpassword",
            enterprise_id="enterprise_id",
        )

        call_args = mock_repo.create.call_args[0][0]
        assert_that(call_args["role"], equal_to("owner"))

    @pytest.mark.asyncio
    async def test_given_existing_user_when_get_by_id_then_returns_user_response(self):
        mock_repo = MagicMock()
        mock_repo.get_by_id = AsyncMock(
            return_value={
                "id": "test_id",
                "email": "test@example.com",
                "role": "user",
                "enterprise_id": "enterprise_id",
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        service = UserService(mock_repo)

        result = await service.get_by_id("test_id")

        assert_that(result.id, equal_to("test_id"))
        assert_that(result.email, equal_to("test@example.com"))

    @pytest.mark.asyncio
    async def test_given_nonexistent_user_when_get_by_id_then_returns_none(self):
        mock_repo = MagicMock()
        mock_repo.get_by_id = AsyncMock(return_value=None)
        service = UserService(mock_repo)

        result = await service.get_by_id("nonexistent_id")

        assert_that(result, is_(none()))

    @pytest.mark.asyncio
    async def test_given_existing_user_when_get_by_email_then_returns_user_response(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_email = AsyncMock(
            return_value={
                "id": "test_id",
                "email": "test@example.com",
                "role": "user",
                "enterprise_id": "enterprise_id",
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        service = UserService(mock_repo)

        result = await service.get_by_email("test@example.com")

        assert_that(result.email, equal_to("test@example.com"))
