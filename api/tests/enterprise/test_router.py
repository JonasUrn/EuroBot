import pytest
from hamcrest import assert_that, equal_to, has_key, is_not

from app.api.user.models import UserRole
from tests.enterprise.steps import EnterpriseCreateBuilder


class TestEnterpriseRouter:
    @pytest.mark.asyncio
    async def test_given_valid_data_when_creating_then_returns_200_and_creates_owner(
        self, make_authenticated_client
    ):
        # Given
        admin_client = await make_authenticated_client(UserRole.ADMIN)
        enterprise_data = (
            EnterpriseCreateBuilder()
            .with_name("Router Test Corp")
            .with_email("router@corp.com")
            .build()
        )

        # When
        response = await admin_client.post("/enterprises", json=enterprise_data)

        # Then
        assert_that(response.status_code, equal_to(200))
        assert_that(response.json(), has_key("id"))
        assert_that(response.json(), has_key("owner_id"))
        assert_that(response.json()["owner_id"], is_not(equal_to("")))

    @pytest.mark.asyncio
    async def test_given_duplicate_name_when_creating_then_returns_409(
        self, make_authenticated_client
    ):
        # Given
        admin_client = await make_authenticated_client(UserRole.ADMIN)
        enterprise_data = (
            EnterpriseCreateBuilder()
            .with_name("Duplicate Name Corp")
            .with_email("first@corp.com")
            .build()
        )
        await admin_client.post("/enterprises", json=enterprise_data)

        # When
        duplicate_data = (
            EnterpriseCreateBuilder()
            .with_name("Duplicate Name Corp")
            .with_email("second@corp.com")
            .build()
        )
        response = await admin_client.post("/enterprises", json=duplicate_data)

        # Then
        assert_that(response.status_code, equal_to(409))
        assert_that(
            response.json()["detail"], equal_to("Enterprise name already exists")
        )

    @pytest.mark.asyncio
    async def test_given_duplicate_email_when_creating_then_returns_409(
        self, make_authenticated_client
    ):
        # Given
        admin_client = await make_authenticated_client(UserRole.ADMIN)
        enterprise_data = (
            EnterpriseCreateBuilder()
            .with_name("First Corp")
            .with_email("duplicate@corp.com")
            .build()
        )
        await admin_client.post("/enterprises", json=enterprise_data)

        # When
        duplicate_data = (
            EnterpriseCreateBuilder()
            .with_name("Second Corp")
            .with_email("duplicate@corp.com")
            .build()
        )
        response = await admin_client.post("/enterprises", json=duplicate_data)

        # Then
        assert_that(response.status_code, equal_to(409))
        assert_that(response.json()["detail"], equal_to("Email already exists"))

    @pytest.mark.asyncio
    async def test_given_existing_enterprise_when_get_by_id_then_returns_enterprise(
        self, make_authenticated_client
    ):
        # Given
        admin_client = await make_authenticated_client(UserRole.ADMIN)
        enterprise_data = (
            EnterpriseCreateBuilder()
            .with_name("Get Corp")
            .with_email("get@corp.com")
            .build()
        )
        create_response = await admin_client.post("/enterprises", json=enterprise_data)
        enterprise_id = create_response.json()["id"]

        # Create employee client whose token contains this enterprise_id
        emp_client = await make_authenticated_client(
            UserRole.EMPLOYEE, enterprise_id=enterprise_id
        )

        # When
        response = await emp_client.get(f"/enterprises/{enterprise_id}")

        # Then
        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["name"], equal_to("Get Corp"))

    @pytest.mark.asyncio
    async def test_given_nonexistent_enterprise_when_get_by_id_then_returns_404(
        self, test_client, make_authenticated_client
    ):
        # Given — create a user whose token has a fake enterprise_id not in DB
        nonexistent_id = "507f1f77bcf86cd799439011"
        emp_client = await make_authenticated_client(
            UserRole.EMPLOYEE, enterprise_id=nonexistent_id
        )

        # When — the router uses current_user.enterprise_id (nonexistent_id)
        response = await emp_client.get(f"/enterprises/{nonexistent_id}")

        # Then
        assert_that(response.status_code, equal_to(404))
        assert_that(response.json()["detail"], equal_to("Enterprise not found"))
