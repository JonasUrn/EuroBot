import pytest
from hamcrest import assert_that, equal_to


class TestHealthRouter:
    @pytest.mark.asyncio
    async def test_given_health_endpoint_when_called_then_returns_healthy_status(
        self, test_client
    ):
        response = await test_client.get("/health")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json(), equal_to({"status": "healthy"}))
