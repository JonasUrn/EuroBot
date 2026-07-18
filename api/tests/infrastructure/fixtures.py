# This file contains general test infrastructure fixtures
# Domain-specific builders are located in their respective test folders:
# - tests/enterprise/steps.py
# - tests/user/steps.py
# Note: Fixtures defined here are also available in conftest.py

import os

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from motor.motor_asyncio import AsyncIOMotorClient

from app.api.infrastructure.database import Database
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
async def test_client(test_db):
    """
    Provides an HTTP test client with test database configured.
    Automatically cleans up connections after test.
    """
    Database.client = AsyncIOMotorClient(_resolve_test_mongodb_uri())
    Database.db = test_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client

    Database.disconnect()
