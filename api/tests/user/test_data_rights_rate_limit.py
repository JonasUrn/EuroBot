import pytest

from app.api.infrastructure.rate_limit import (
    SimpleRateLimiter,
    data_rights_rate_limiter,
)
from app.main import app


@pytest.fixture
def enforced_rate_limit():
    """
    conftest lifts the data-rights limiter for every other test, because it is
    per-IP and in-memory and its window would otherwise bleed across the suite.
    This puts a fresh one back for the tests that are actually about it.
    """
    limiter = SimpleRateLimiter(max_requests=2, window_seconds=300)
    app.dependency_overrides[data_rights_rate_limiter] = limiter
    yield
    app.dependency_overrides[data_rights_rate_limiter] = lambda: None


class TestDataRightsRateLimit:
    @pytest.mark.asyncio
    async def test_given_repeated_exports_when_over_limit_then_rejected(
        self, anonymous_client, enforced_rate_limit
    ):
        """
        An export is a bulk read of everything held about a person. There is no
        legitimate high-frequency use, and leaving it unbounded would make the
        endpoint a convenient scraper for anyone holding a widget token.
        """
        first = await anonymous_client.get("/users/me/export")
        second = await anonymous_client.get("/users/me/export")
        third = await anonymous_client.get("/users/me/export")

        assert first.status_code == 200
        assert second.status_code == 200
        assert third.status_code == 429

    @pytest.mark.asyncio
    async def test_given_erasure_token_requests_when_over_limit_then_rejected(
        self, anonymous_client, enforced_rate_limit
    ):
        await anonymous_client.post("/users/me/data/erasure-token")
        await anonymous_client.post("/users/me/data/erasure-token")
        third = await anonymous_client.post("/users/me/data/erasure-token")

        assert third.status_code == 429
