from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import jwt
import pytest
from fastapi import HTTPException
from hamcrest import assert_that, equal_to, is_not, none

from app.api.auth.service import AuthService
from app.api.user.models import UserResponse, UserRole, UserStatus
from app.config import config


class TestAuthService:
    def _create_mock_user(
        self,
        user_id: str = "user_123",
        email: str = "test@test.com",
        role: UserRole = UserRole.ADMIN,
        enterprise_id: str = "ent_123",
    ) -> UserResponse:
        return UserResponse(
            id=user_id,
            email=email,
            role=role,
            status=UserStatus.ACTIVE,
            enterprise_id=enterprise_id,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )

    def _create_service(
        self,
        mock_user_service: MagicMock = None,
        mock_enterprise_service: MagicMock = None,
        mock_signup_code_service: MagicMock = None,
        mock_browser_session_repository: MagicMock = None,
    ) -> AuthService:
        if mock_user_service is None:
            mock_user_service = MagicMock()
        if mock_enterprise_service is None:
            mock_enterprise_service = MagicMock()
        if mock_signup_code_service is None:
            mock_signup_code_service = self._default_signup_code_service()
        return AuthService(
            mock_user_service,
            mock_enterprise_service,
            mock_signup_code_service,
            browser_session_repository=mock_browser_session_repository,
        )

    @staticmethod
    def _default_signup_code_service() -> MagicMock:
        """A mock SignupCodeService that accepts any code by default."""
        mock_service = MagicMock()
        mock_service.consume = AsyncMock(
            return_value={
                "id": "test_signup_code_id",
                "max_active_companies_override": True,
            }
        )
        mock_service.restore = AsyncMock(return_value=None)
        mock_service.finalize = AsyncMock(return_value=None)
        return mock_service

    def test_given_valid_user_when_create_access_token_then_returns_jwt(self):
        service = self._create_service()
        user = self._create_mock_user()

        token = service.create_access_token(user)

        assert_that(token, is_not(none()))
        decoded = jwt.decode(
            token, config["jwt_secret_key"], algorithms=[config["jwt_algorithm"]]
        )
        assert_that(decoded["sub"], equal_to("user_123"))
        assert_that(decoded["email"], equal_to("test@test.com"))
        assert_that(decoded["role"], equal_to("admin"))
        assert_that(decoded["enterprise_id"], equal_to("ent_123"))

    def test_given_valid_token_when_decode_then_returns_payload(self):
        service = self._create_service()
        user = self._create_mock_user()
        token = service.create_access_token(user)

        payload = service.decode_token(token)

        assert_that(payload.sub, equal_to("user_123"))
        assert_that(payload.email, equal_to("test@test.com"))
        assert_that(payload.role, equal_to(UserRole.ADMIN))
        assert_that(payload.enterprise_id, equal_to("ent_123"))

    def test_given_expired_token_when_decode_then_raises_401(self):
        service = self._create_service()
        expired_payload = {
            "sub": "user_123",
            "email": "test@test.com",
            "role": "admin",
            "enterprise_id": "ent_123",
            "exp": 0,
            "iat": 0,
        }
        expired_token = jwt.encode(
            expired_payload, config["jwt_secret_key"], algorithm=config["jwt_algorithm"]
        )

        with pytest.raises(HTTPException) as exc_info:
            service.decode_token(expired_token)

        assert_that(exc_info.value.status_code, equal_to(401))
        assert_that(exc_info.value.detail, equal_to("Token has expired"))

    def test_given_invalid_token_when_decode_then_raises_401(self):
        service = self._create_service()

        with pytest.raises(HTTPException) as exc_info:
            service.decode_token("invalid.token.here")

        assert_that(exc_info.value.status_code, equal_to(401))
        assert_that(exc_info.value.detail, equal_to("Invalid token"))

    @pytest.mark.asyncio
    async def test_given_valid_credentials_when_login_then_returns_token(self):
        mock_user_service = MagicMock()
        mock_user_service.repository = MagicMock()
        mock_user_service.repository.get_by_email = AsyncMock(
            return_value={
                "id": "user_123",
                "email": "test@test.com",
                "role": "admin",
                "enterprise_id": "ent_123",
                "password_hash": "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.VTtYPgq1vK5qHC",
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        mock_user_service.get_by_email = AsyncMock(
            return_value=UserResponse(
                id="user_123",
                email="test@test.com",
                role=UserRole.ADMIN,
                status=UserStatus.ACTIVE,
                enterprise_id="ent_123",
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
        mock_enterprise_service = MagicMock()
        service = AuthService(
            mock_user_service,
            mock_enterprise_service,
            self._default_signup_code_service(),
        )

        import bcrypt

        password = "password123"
        mock_user_service.repository.get_by_email.return_value["password_hash"] = (
            bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
        )

        result = await service.login("test@test.com", password)

        assert_that(result.access_token, is_not(none()))
        assert_that(result.token_type, equal_to("bearer"))

    @pytest.mark.asyncio
    async def test_given_invalid_email_when_login_then_raises_401(self):
        mock_user_service = MagicMock()
        mock_user_service.repository = MagicMock()
        mock_user_service.repository.get_by_email = AsyncMock(return_value=None)
        mock_enterprise_service = MagicMock()
        service = self._create_service(mock_user_service, mock_enterprise_service)

        with pytest.raises(HTTPException) as exc_info:
            await service.login("nonexistent@test.com", "password123")

        assert_that(exc_info.value.status_code, equal_to(401))
        assert_that(exc_info.value.detail, equal_to("Invalid email or password"))

    @pytest.mark.asyncio
    async def test_given_invalid_password_when_login_then_raises_401(self):
        import bcrypt

        mock_user_service = MagicMock()
        mock_user_service.repository = MagicMock()
        mock_user_service.repository.get_by_email = AsyncMock(
            return_value={
                "id": "user_123",
                "email": "test@test.com",
                "role": "admin",
                "enterprise_id": "ent_123",
                "password_hash": bcrypt.hashpw(
                    b"correct_password", bcrypt.gensalt()
                ).decode(),
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        )
        mock_enterprise_service = MagicMock()
        service = self._create_service(mock_user_service, mock_enterprise_service)

        with pytest.raises(HTTPException) as exc_info:
            await service.login("test@test.com", "wrong_password")

        assert_that(exc_info.value.status_code, equal_to(401))
        assert_that(exc_info.value.detail, equal_to("Invalid email or password"))

    @pytest.mark.asyncio
    async def test_given_valid_data_when_register_then_creates_enterprise_and_returns_token(
        self,
    ):
        mock_user_service = MagicMock()
        mock_user_service.get_by_email = AsyncMock(
            return_value=UserResponse(
                id="user_123",
                email="admin@newcompany.com",
                role=UserRole.OWNER,
                status=UserStatus.ACTIVE,
                enterprise_id="ent_123",
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
        mock_enterprise_service = MagicMock()
        mock_enterprise_service.create = AsyncMock(return_value=MagicMock())
        service = self._create_service(mock_user_service, mock_enterprise_service)

        result = await service.register(
            company_name="New Company",
            admin_email="admin@newcompany.com",
            admin_password="SecurePassword123!",
            signup_code="test-signup-code",
            privacy_accepted=True,
        )

        assert_that(result.access_token, is_not(none()))
        mock_enterprise_service.create.assert_called_once()

    @pytest.mark.asyncio
    async def test_given_valid_data_when_register_customer_then_returns_token(self):
        mock_user_service = MagicMock()
        mock_user_service.get_by_email = AsyncMock(return_value=None)
        mock_user_service.create = AsyncMock(
            return_value=UserResponse(
                id="user_123",
                email="customer@test.com",
                role=UserRole.USER,
                status=UserStatus.ACTIVE,
                enterprise_id=None,
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
        mock_enterprise_service = MagicMock()
        service = self._create_service(mock_user_service, mock_enterprise_service)

        result = await service.register_customer(
            email="customer@test.com",
            password="SecurePassword123!",
            privacy_accepted=True,
        )

        assert_that(result.access_token, is_not(none()))
        assert_that(result.token_type, equal_to("bearer"))
        mock_user_service.create.assert_called_once()

    @pytest.mark.asyncio
    async def test_given_valid_data_when_register_customer_then_user_has_no_enterprise_id(
        self,
    ):
        mock_user_service = MagicMock()
        mock_user_service.get_by_email = AsyncMock(return_value=None)
        created_user = UserResponse(
            id="user_123",
            email="customer@test.com",
            role=UserRole.USER,
            status=UserStatus.ACTIVE,
            enterprise_id=None,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        mock_user_service.create = AsyncMock(return_value=created_user)
        mock_enterprise_service = MagicMock()
        service = self._create_service(mock_user_service, mock_enterprise_service)

        await service.register_customer(
            email="customer@test.com",
            password="SecurePassword123!",
            privacy_accepted=True,
        )

        call_kwargs = mock_user_service.create.call_args[0][0]
        assert_that(call_kwargs.enterprise_id, equal_to(None))
        assert_that(call_kwargs.role, equal_to(UserRole.USER))

    @pytest.mark.asyncio
    async def test_given_duplicate_email_when_register_customer_then_raises_409(self):
        mock_user_service = MagicMock()
        mock_user_service.get_by_email = AsyncMock(
            return_value=UserResponse(
                id="user_123",
                email="existing@test.com",
                role=UserRole.USER,
                status=UserStatus.ACTIVE,
                enterprise_id=None,
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
        mock_enterprise_service = MagicMock()
        service = self._create_service(mock_user_service, mock_enterprise_service)

        with pytest.raises(HTTPException) as exc_info:
            await service.register_customer(
                email="existing@test.com",
                password="SecurePassword123!",
                privacy_accepted=True,
            )

        assert_that(exc_info.value.status_code, equal_to(409))
        assert_that(exc_info.value.detail, equal_to("Email already exists"))

    @pytest.mark.asyncio
    async def test_given_anonymous_user_when_create_access_token_then_uses_anonymous_expiration(
        self,
    ):
        service = self._create_service()
        user = UserResponse(
            id="anon_user_123",
            email=None,
            role=UserRole.ANONYMOUS,
            status=UserStatus.ACTIVE,
            enterprise_id="ent_123",
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )

        token = service.create_access_token(user)

        decoded = jwt.decode(
            token, config["jwt_secret_key"], algorithms=[config["jwt_algorithm"]]
        )
        token_lifetime_minutes = (decoded["exp"] - decoded["iat"]) / 60
        assert_that(
            token_lifetime_minutes,
            equal_to(float(config["jwt_anonymous_expiration_minutes"])),
        )

    @pytest.mark.asyncio
    async def test_given_valid_enterprise_when_create_anonymous_then_creates_anonymous_user(
        self,
    ):
        mock_user_service = MagicMock()
        mock_enterprise_service = MagicMock()
        mock_enterprise_service.get_by_id = AsyncMock(
            return_value={"id": "ent_123", "name": "Test Enterprise"}
        )
        mock_user_service.create = AsyncMock(
            return_value=UserResponse(
                id="anon_user_123",
                email=None,
                role=UserRole.ANONYMOUS,
                status=UserStatus.ACTIVE,
                enterprise_id="ent_123",
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
        service = AuthService(mock_user_service, mock_enterprise_service, MagicMock())

        result = await service.create_anonymous_user("ent_123")

        assert_that(result.access_token, is_not(none()))
        assert_that(result.token_type, equal_to("bearer"))
        call_arg = mock_user_service.create.call_args[0][0]
        assert_that(call_arg.role, equal_to(UserRole.ANONYMOUS))
        assert_that(call_arg.email, equal_to(None))
        assert_that(call_arg.enterprise_id, equal_to("ent_123"))

    @pytest.mark.asyncio
    async def test_given_nonexistent_enterprise_when_create_anonymous_then_raises_404(
        self,
    ):
        mock_user_service = MagicMock()
        mock_enterprise_service = MagicMock()
        mock_enterprise_service.get_by_id = AsyncMock(return_value=None)
        service = AuthService(mock_user_service, mock_enterprise_service, MagicMock())

        with pytest.raises(HTTPException) as exc_info:
            await service.create_anonymous_user("nonexistent_enterprise")

        assert_that(exc_info.value.status_code, equal_to(404))
        assert_that(exc_info.value.detail, equal_to("Enterprise not found"))

    @pytest.mark.asyncio
    async def test_given_anonymous_user_when_remembering_then_stores_hash_and_consent(
        self,
    ):
        browser_repo = MagicMock()
        browser_repo.create_session = AsyncMock(return_value={})
        service = self._create_service(mock_browser_session_repository=browser_repo)
        user = self._create_mock_user(
            user_id="anon_1",
            email=None,
            role=UserRole.ANONYMOUS,
            enterprise_id="ent_1",
        )

        result = await service.create_browser_session(user)

        payload = browser_repo.create_session.await_args.args[0]
        assert_that(payload.get("browser_token"), none())
        assert_that(payload["user_id"], equal_to("anon_1"))
        assert_that(payload["enterprise_id"], equal_to("ent_1"))
        assert_that(
            payload["policy_version"], equal_to(config["privacy_policy_version"])
        )
        assert_that(
            payload["token_hash"],
            equal_to(service._hash_browser_token(result.browser_token)),
        )

    @pytest.mark.asyncio
    async def test_given_valid_browser_token_when_resuming_then_rotates_and_returns_jwt(
        self,
    ):
        browser_repo = MagicMock()
        browser_repo.consume_and_rotate = AsyncMock(
            return_value={"user_id": "anon_1", "enterprise_id": "ent_1"}
        )
        user_service = MagicMock()
        user_service.get_by_id = AsyncMock(
            return_value=self._create_mock_user(
                user_id="anon_1",
                email=None,
                role=UserRole.ANONYMOUS,
                enterprise_id="ent_1",
            )
        )
        service = self._create_service(
            mock_user_service=user_service,
            mock_browser_session_repository=browser_repo,
        )

        result = await service.resume_browser_session("ent_1", "a" * 43)

        assert_that(result.access_token, is_not(none()))
        assert_that(result.browser_token == "a" * 43, equal_to(False))
        kwargs = browser_repo.consume_and_rotate.await_args.kwargs
        assert_that(
            kwargs["token_hash"],
            equal_to(service._hash_browser_token("a" * 43)),
        )
        assert_that(
            kwargs["replacement_hash"],
            equal_to(service._hash_browser_token(result.browser_token)),
        )

    @pytest.mark.asyncio
    async def test_given_invalid_browser_token_when_resuming_then_raises_401(self):
        browser_repo = MagicMock()
        browser_repo.consume_and_rotate = AsyncMock(return_value=None)
        service = self._create_service(mock_browser_session_repository=browser_repo)

        with pytest.raises(HTTPException) as exc_info:
            await service.resume_browser_session("ent_1", "a" * 43)

        assert_that(exc_info.value.status_code, equal_to(401))

    @pytest.mark.asyncio
    async def test_given_user_creation_fails_when_register_then_raises_500(self):
        mock_user_service = MagicMock()
        mock_user_service.get_by_email = AsyncMock(return_value=None)
        mock_enterprise_service = MagicMock()
        mock_enterprise_service.create = AsyncMock(return_value=MagicMock())
        service = self._create_service(mock_user_service, mock_enterprise_service)

        with pytest.raises(HTTPException) as exc_info:
            await service.register(
                company_name="New Company",
                admin_email="admin@newcompany.com",
                admin_password="SecurePassword123!",
                signup_code="test-signup-code",
                privacy_accepted=True,
            )

        assert_that(exc_info.value.status_code, equal_to(500))
        assert_that(
            exc_info.value.detail,
            equal_to(
                "Account setup failed after company registration. "
                "Please try again or contact support."
            ),
        )
