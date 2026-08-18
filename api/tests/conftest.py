import os
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import jwt
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from motor.motor_asyncio import AsyncIOMotorClient

from app.api.infrastructure.database import AuditDatabase, Database
from app.api.infrastructure.langchain.vector_store import get_vector_store
from app.api.infrastructure.rate_limit import (
    data_rights_rate_limiter,
    register_rate_limiter,
)
from app.api.signup_codes.service import SignupCodeService
from app.api.user.models import UserCreate, UserResponse, UserRole
from app.api.user.repository import UserRepository
from app.api.user.service import UserService
from app.config import config
from app.main import app


def _resolve_test_mongodb_uri() -> str:
    mongodb_uri = os.getenv("MONGODB_URI", config["mongodb_uri"])
    if os.path.exists("/.dockerenv") and "localhost" in mongodb_uri:
        return mongodb_uri.replace("localhost", "mongo")
    return mongodb_uri


@pytest.fixture(scope="session")
def event_loop_policy():
    import asyncio

    return asyncio.DefaultEventLoopPolicy()


@pytest_asyncio.fixture
async def test_db():
    """
    Provides a test database instance.
    Data is isolated from development database and gets cleaned after each test.
    """
    client = AsyncIOMotorClient(_resolve_test_mongodb_uri())
    db = client[config["database_name"]]

    yield db

    # Clean up all collections after test
    collections = await db.list_collection_names()
    for collection in collections:
        await db[collection].delete_many({})

    client.close()


@pytest_asyncio.fixture
async def audit_db():
    """
    The audit log lives in a separate database (see
    docs/ops/audit-log-mongo-roles.md), so it needs its own wipe between tests.

    Dropped rather than emptied: the hash chain is keyed on a monotonic `seq`
    per chain, and a leftover unique index plus stale documents would make the
    next test's first record collide.
    """
    client = AsyncIOMotorClient(_resolve_test_mongodb_uri())
    db = client[config["audit_database_name"]]
    AuditDatabase.client = client
    AuditDatabase.db = db

    yield db

    await client.drop_database(config["audit_database_name"])
    client.close()
    AuditDatabase.client = None
    AuditDatabase.db = None


@pytest_asyncio.fixture
async def test_client(test_db, audit_db):
    """
    Provides an HTTP test client with test database configured.
    Automatically cleans up connections after test.
    """
    Database.client = AsyncIOMotorClient(_resolve_test_mongodb_uri())
    Database.db = test_db
    config.values["email_delivery_mode"] = "outbox"
    config.values["frontend_base_url"] = "http://localhost:3000"

    # Mock vector store for tests to avoid calling external APIs
    def mock_vector_store():
        mock_store = MagicMock()
        mock_store.aadd_documents = AsyncMock(return_value=None)
        mock_store.delete_document = AsyncMock(return_value=None)
        mock_store.as_retriever = MagicMock()
        return mock_store

    app.dependency_overrides[get_vector_store] = mock_vector_store

    # Bypass signup-code validation for auth tests. Admin/signup-code flows
    # should be tested separately with the real service.
    def mock_signup_code_service():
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

    app.dependency_overrides[SignupCodeService] = mock_signup_code_service
    app.dependency_overrides[register_rate_limiter] = lambda: None
    # The data-rights limiter is per-IP and in-memory, so its window would
    # otherwise carry across tests -- every test shares one client host. Lifted
    # deliberately in tests/user/test_data_rights_rate_limit.py.
    app.dependency_overrides[data_rights_rate_limiter] = lambda: None

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client

    app.dependency_overrides.clear()
    Database.disconnect()


@pytest_asyncio.fixture
async def enterprise_id(test_client) -> str:
    """Creates a real enterprise via the API and returns its ID."""
    unique_suffix = uuid.uuid4().hex[:8]
    response = await test_client.post(
        "/auth/register",
        json={
            "company_name": f"Test Enterprise {unique_suffix}",
            "admin_email": f"owner_{unique_suffix}@test.com",
            "admin_password": "SecurePassword123!",
            "privacy_accepted": True,
            "signup_code": "test-signup-code",
        },
    )
    token = response.json()["access_token"]
    payload = jwt.decode(
        token, config["jwt_secret_key"], algorithms=[config["jwt_algorithm"]]
    )
    return payload["enterprise_id"]


async def _create_user_in_db(
    test_db, role: UserRole, enterprise_id: str = "test_enterprise_id"
) -> UserResponse:
    """Creates a real user in the test database and returns the UserResponse."""
    user_repo = UserRepository(test_db)
    user_service = UserService(user_repo)
    unique_suffix = uuid.uuid4().hex[:8]
    return await user_service.create(
        UserCreate(
            email=f"test_{role.value}_{unique_suffix}@example.com",
            role=role,
            enterprise_id=enterprise_id,
            password="testpassword123",
        )
    )


def _create_jwt_token(user: UserResponse) -> str:
    """Creates a real signed JWT token for the given user."""
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": user.id,
            "email": user.email,
            "role": user.role.value,
            "enterprise_id": user.enterprise_id,
            "exp": int((now + timedelta(minutes=60)).timestamp()),
            "iat": int(now.timestamp()),
        },
        config["jwt_secret_key"],
        algorithm=config["jwt_algorithm"],
    )


@pytest_asyncio.fixture
async def employee_client(test_client, test_db, enterprise_id):
    """
    Authenticated AsyncClient as a real EMPLOYEE user with a valid JWT token.
    Access user info via client.user and client.enterprise_id.
    """
    user = await _create_user_in_db(test_db, UserRole.EMPLOYEE, enterprise_id)
    token = _create_jwt_token(user)

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"Authorization": f"Bearer {token}"},
    ) as client:
        client.user = user
        client.enterprise_id = enterprise_id
        yield client


@pytest_asyncio.fixture
async def user_client(test_client, test_db, enterprise_id):
    """
    Authenticated AsyncClient as a real USER with a valid JWT token.
    Access user info via client.user and client.enterprise_id.
    """
    user = await _create_user_in_db(test_db, UserRole.USER, enterprise_id)
    token = _create_jwt_token(user)

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"Authorization": f"Bearer {token}"},
    ) as client:
        client.user = user
        client.enterprise_id = enterprise_id
        yield client


@pytest_asyncio.fixture
async def anonymous_client(test_client, test_db, enterprise_id):
    """
    Authenticated AsyncClient as a real ANONYMOUS user with a valid JWT token.
    Access user info via client.user and client.enterprise_id.
    """
    user_repo = UserRepository(test_db)
    user_service = UserService(user_repo)
    user = await user_service.create(
        UserCreate(email=None, role=UserRole.ANONYMOUS, enterprise_id=enterprise_id)
    )
    token = _create_jwt_token(user)

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"Authorization": f"Bearer {token}"},
    ) as client:
        client.user = user
        client.enterprise_id = enterprise_id
        yield client


@pytest_asyncio.fixture
async def make_authenticated_client(test_client, test_db, enterprise_id):
    """
    Factory fixture for creating an authenticated client with a specific role
    and enterprise_id. Defaults to the shared test enterprise_id.

    Usage:
        emp_client = await make_authenticated_client(UserRole.EMPLOYEE)
        emp_client = await make_authenticated_client(UserRole.EMPLOYEE, enterprise_id="other_id")
    """
    from app.main import app

    created_clients: list[AsyncClient] = []
    default_enterprise_id = enterprise_id

    async def _factory(
        role: UserRole, enterprise_id: str = default_enterprise_id
    ) -> AsyncClient:
        user = await _create_user_in_db(test_db, role, enterprise_id)
        token = _create_jwt_token(user)

        transport = ASGITransport(app=app)
        client = AsyncClient(
            transport=transport,
            base_url="http://test",
            headers={"Authorization": f"Bearer {token}"},
        )
        await client.__aenter__()
        client.user = user
        client.enterprise_id = enterprise_id
        created_clients.append(client)
        return client

    yield _factory

    for client in created_clients:
        await client.__aexit__(None, None, None)
