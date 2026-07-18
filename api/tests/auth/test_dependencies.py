from datetime import UTC, datetime, timedelta

import jwt
import pytest
from hamcrest import assert_that, equal_to

from app.api.user.models import UserRole
from app.config import config


def _make_expired_token() -> str:
    """Creates a cryptographically valid JWT token that is already expired."""
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": "507f1f77bcf86cd799439011",
            "email": "expired@example.com",
            "role": UserRole.USER.value,
            "enterprise_id": "test_enterprise_id",
            "exp": int((now - timedelta(minutes=1)).timestamp()),
            "iat": int(now.timestamp()),
        },
        config["jwt_secret_key"],
        algorithm=config["jwt_algorithm"],
    )


def _make_ghost_user_token(role: UserRole = UserRole.USER) -> str:
    """Creates a valid JWT token whose user_id does not exist in the database."""
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": "507f1f77bcf86cd799439011",  # valid ObjectId but no user in DB
            "email": "ghost@example.com",
            "role": role.value,
            "enterprise_id": "test_enterprise_id",
            "exp": int((now + timedelta(minutes=60)).timestamp()),
            "iat": int(now.timestamp()),
        },
        config["jwt_secret_key"],
        algorithm=config["jwt_algorithm"],
    )


class TestGetCurrentUser:
    """
    Tests for the get_current_user dependency.
    Covers token extraction, validation, and user lookup.
    Uses GET /conversations (require_user) as the test route.
    """

    @pytest.mark.asyncio
    async def test_given_no_token_when_accessing_protected_route_then_returns_401(
        self, test_client
    ):
        """No Authorization header returns 401 (not authenticated)."""
        response = await test_client.get("/conversations")

        assert_that(response.status_code, equal_to(401))

    @pytest.mark.asyncio
    async def test_given_invalid_token_when_accessing_protected_route_then_returns_401(
        self, test_client
    ):
        """A malformed token string fails JWT decoding and returns 401."""
        response = await test_client.get(
            "/conversations",
            headers={"Authorization": "Bearer not.a.valid.jwt"},
        )

        assert_that(response.status_code, equal_to(401))
        assert_that(response.json()["detail"], equal_to("Invalid token"))

    @pytest.mark.asyncio
    async def test_given_expired_token_when_accessing_protected_route_then_returns_401(
        self, test_client
    ):
        """A correctly signed but expired token returns 401."""
        token = _make_expired_token()

        response = await test_client.get(
            "/conversations",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert_that(response.status_code, equal_to(401))
        assert_that(response.json()["detail"], equal_to("Token has expired"))

    @pytest.mark.asyncio
    async def test_given_valid_token_with_nonexistent_user_when_accessing_route_then_returns_401(
        self, test_client
    ):
        """Token signature is valid but user_id in it does not exist in the DB."""
        token = _make_ghost_user_token()

        response = await test_client.get(
            "/conversations",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert_that(response.status_code, equal_to(401))
        assert_that(response.json()["detail"], equal_to("User not found"))


class TestRequireRole:
    """
    Tests for the require_role dependency and role hierarchy.

    Role hierarchy: OWNER > ADMIN > EMPLOYEE  (USER is a separate role)

    Routes used:
      - GET /conversations  →  require_user   (only UserRole.USER)
      - GET /documents      →  require_employee (EMPLOYEE, ADMIN, OWNER)
    """

    @pytest.mark.asyncio
    async def test_given_employee_token_when_accessing_user_only_route_then_returns_403(
        self, employee_client
    ):
        """EMPLOYEE cannot access require_user routes."""
        response = await employee_client.get("/conversations")

        assert_that(response.status_code, equal_to(403))
        assert_that(response.json()["detail"], equal_to("Insufficient permissions"))

    @pytest.mark.asyncio
    async def test_given_user_token_when_accessing_employee_route_then_returns_403(
        self, user_client
    ):
        """USER cannot access require_employee routes."""
        response = await user_client.get("/documents")

        assert_that(response.status_code, equal_to(403))
        assert_that(response.json()["detail"], equal_to("Insufficient permissions"))

    @pytest.mark.asyncio
    async def test_given_admin_token_when_accessing_employee_route_then_passes(
        self, make_authenticated_client
    ):
        """ADMIN can access require_employee routes (ADMIN > EMPLOYEE)."""
        admin_client = await make_authenticated_client(UserRole.ADMIN)

        response = await admin_client.get("/documents")

        assert_that(response.status_code, equal_to(200))

    @pytest.mark.asyncio
    async def test_given_owner_token_when_accessing_employee_route_then_passes(
        self, make_authenticated_client
    ):
        """OWNER can access require_employee routes (OWNER > ADMIN > EMPLOYEE)."""
        owner_client = await make_authenticated_client(UserRole.OWNER)

        response = await owner_client.get("/documents")

        assert_that(response.status_code, equal_to(200))


class TestRequireOwner:
    """
    Tests for require_owner dependency (only UserRole.OWNER passes).
    No owner-only routes exist yet, so we temporarily override GET /documents
    with require_owner to verify the dependency behavior.
    """

    @pytest.mark.asyncio
    async def test_given_owner_token_when_accessing_owner_only_route_then_passes(
        self, make_authenticated_client
    ):
        """OWNER can access require_owner routes."""
        from app.api.auth.dependencies import require_employee, require_owner
        from app.main import app

        owner_client = await make_authenticated_client(UserRole.OWNER)
        app.dependency_overrides[require_employee] = require_owner
        try:
            response = await owner_client.get("/documents")
            assert_that(response.status_code, equal_to(200))
        finally:
            del app.dependency_overrides[require_employee]

    @pytest.mark.asyncio
    async def test_given_admin_token_when_accessing_owner_only_route_then_returns_403(
        self, make_authenticated_client
    ):
        """ADMIN cannot access require_owner routes — owner-only means only OWNER."""
        from app.api.auth.dependencies import require_employee, require_owner
        from app.main import app

        admin_client = await make_authenticated_client(UserRole.ADMIN)
        app.dependency_overrides[require_employee] = require_owner
        try:
            response = await admin_client.get("/documents")
            assert_that(response.status_code, equal_to(403))
            assert_that(response.json()["detail"], equal_to("Insufficient permissions"))
        finally:
            del app.dependency_overrides[require_employee]
