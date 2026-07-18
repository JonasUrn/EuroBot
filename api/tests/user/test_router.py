import pytest
from hamcrest import (
    assert_that,
    equal_to,
    greater_than_or_equal_to,
    has_key,
    has_length,
)

from tests.user.steps import UserCreateBuilder


class TestUserRouter:
    @pytest.mark.asyncio
    async def test_given_valid_user_data_when_creating_then_returns_200(
        self, employee_client
    ):
        # Given
        user_data = (
            UserCreateBuilder()
            .with_email("router_create@example.com")
            .with_enterprise_id(employee_client.enterprise_id)
            .build()
        )

        # When
        response = await employee_client.post("/users", json=user_data)

        # Then
        assert_that(response.status_code, equal_to(200))
        assert_that(response.json(), has_key("id"))
        assert_that(response.json()["email"], equal_to("router_create@example.com"))
        assert_that(response.json()["status"], equal_to("pending"))

    @pytest.mark.asyncio
    async def test_given_duplicate_email_when_creating_then_returns_409(
        self, employee_client
    ):
        # Given
        user_data = (
            UserCreateBuilder()
            .with_email("duplicate@example.com")
            .with_enterprise_id(employee_client.enterprise_id)
            .build()
        )
        await employee_client.post("/users", json=user_data)

        # When
        response = await employee_client.post("/users", json=user_data)

        # Then
        assert_that(response.status_code, equal_to(409))
        assert_that(response.json()["detail"], equal_to("Email already exists"))

    @pytest.mark.asyncio
    async def test_given_existing_user_when_get_by_id_then_returns_user(
        self, employee_client
    ):
        # Given
        user_data = (
            UserCreateBuilder()
            .with_email("get_user@example.com")
            .with_enterprise_id(employee_client.enterprise_id)
            .build()
        )
        create_response = await employee_client.post("/users", json=user_data)
        user_id = create_response.json()["id"]

        # When
        response = await employee_client.get(f"/users/{user_id}")

        # Then
        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["email"], equal_to("get_user@example.com"))

    @pytest.mark.asyncio
    async def test_given_nonexistent_user_when_get_by_id_then_returns_404(
        self, employee_client
    ):
        # Given
        nonexistent_id = "507f1f77bcf86cd799439011"

        # When
        response = await employee_client.get(f"/users/{nonexistent_id}")

        # Then
        assert_that(response.status_code, equal_to(404))
        assert_that(response.json()["detail"], equal_to("User not found"))

    @pytest.mark.asyncio
    async def test_given_existing_user_when_deleting_then_returns_204(
        self, employee_client
    ):
        # Given
        user_data = (
            UserCreateBuilder()
            .with_email("delete_me@example.com")
            .with_enterprise_id(employee_client.enterprise_id)
            .build()
        )
        create_response = await employee_client.post("/users", json=user_data)
        user_id = create_response.json()["id"]

        # When
        response = await employee_client.delete(f"/users/{user_id}")

        # Then
        assert_that(response.status_code, equal_to(204))

    @pytest.mark.asyncio
    async def test_given_owner_user_when_deleting_then_returns_403(
        self, employee_client
    ):
        users_response = await employee_client.get(
            f"/users/organization/{employee_client.enterprise_id}"
        )
        owner = next(u for u in users_response.json() if u["role"] == "owner")

        response = await employee_client.delete(f"/users/{owner['id']}")

        assert_that(response.status_code, equal_to(403))
        assert_that(response.json()["detail"], equal_to("Cannot delete the owner"))

    @pytest.mark.asyncio
    async def test_given_nonexistent_user_when_deleting_then_returns_404(
        self, employee_client
    ):
        # Given
        nonexistent_id = "507f1f77bcf86cd799439011"

        # When
        response = await employee_client.delete(f"/users/{nonexistent_id}")

        # Then
        assert_that(response.status_code, equal_to(404))
        assert_that(response.json()["detail"], equal_to("User not found"))

    @pytest.mark.asyncio
    async def test_given_users_with_enterprise_when_getting_organization_users_then_returns_list(
        self, employee_client
    ):
        # Given
        enterprise_id = employee_client.enterprise_id
        user_data = (
            UserCreateBuilder()
            .with_email("org_user1@example.com")
            .with_enterprise_id(enterprise_id)
            .build()
        )
        await employee_client.post("/users", json=user_data)

        # When
        response = await employee_client.get(f"/users/organization/{enterprise_id}")

        # Then
        assert_that(response.status_code, equal_to(200))
        assert_that(response.json(), has_length(greater_than_or_equal_to(1)))
        assert_that(response.json()[0]["enterprise_id"], equal_to(enterprise_id))

    @pytest.mark.asyncio
    async def test_given_other_enterprise_when_getting_organization_users_then_returns_403(
        self, employee_client
    ):
        # Given
        enterprise_id = "nonexistent_enterprise_xyz"

        # When
        response = await employee_client.get(f"/users/organization/{enterprise_id}")

        # Then
        assert_that(response.status_code, equal_to(403))
        assert_that(response.json()["detail"], equal_to("Insufficient permissions"))
