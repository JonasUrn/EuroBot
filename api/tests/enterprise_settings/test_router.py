import pytest
from hamcrest import assert_that, equal_to, has_length

from app.api.user.models import UserRole
from tests.enterprise_settings.steps import OrgSettingsDataBuilder


async def _seed_settings(test_db, enterprise_id: str, title: str = "Test Org") -> dict:
    """Insert an org_settings document directly, bypassing the service layer."""
    data = (
        OrgSettingsDataBuilder()
        .with_enterprise_id(enterprise_id)
        .with_title(title)
        .build()
    )
    result = await test_db["enterprise_settings"].insert_one(data)
    data["id"] = str(result.inserted_id)
    return data


class TestOrgSettingsPublicRouter:
    # --- GET /org-settings/public ---

    @pytest.mark.asyncio
    async def test_given_existing_settings_when_calling_public_then_returns_list(
        self, test_client, test_db
    ):
        await _seed_settings(test_db, "ent_pub_1", title="Public Org 1")
        await _seed_settings(test_db, "ent_pub_2", title="Public Org 2")

        response = await test_client.get("/org-settings/public")

        assert_that(response.status_code, equal_to(200))
        titles = [item["title"] for item in response.json()]
        assert_that("Public Org 1" in titles, equal_to(True))
        assert_that("Public Org 2" in titles, equal_to(True))

    @pytest.mark.asyncio
    async def test_given_no_auth_when_calling_public_then_returns_200(
        self, test_client, test_db
    ):
        await _seed_settings(test_db, "ent_pub_noauth", title="No Auth Org")

        response = await test_client.get("/org-settings/public")

        assert_that(response.status_code, equal_to(200))

    @pytest.mark.asyncio
    async def test_given_public_response_then_contains_widget_safe_fields(
        self, test_client, test_db
    ):
        await _seed_settings(test_db, "ent_pub_fields", title="Fields Org")

        response = await test_client.get("/org-settings/public")

        assert_that(response.status_code, equal_to(200))
        items = [i for i in response.json() if i["enterprise_id"] == "ent_pub_fields"]
        assert_that(items, has_length(1))
        assert_that(
            set(items[0].keys()),
            equal_to({"enterprise_id", "title", "logo", "default_language"}),
        )
        assert_that(items[0]["default_language"], equal_to("english"))


class TestOrgSettingsRouter:
    # --- GET /org-settings ---

    @pytest.mark.asyncio
    async def test_given_employee_when_get_then_returns_200_with_settings(
        self, test_client, test_db, make_authenticated_client
    ):
        # Given
        enterprise_id = "ent_get_employee"
        await _seed_settings(test_db, enterprise_id, title="Employee Org")
        client = await make_authenticated_client(
            UserRole.EMPLOYEE, enterprise_id=enterprise_id
        )

        # When
        response = await client.get("/org-settings")

        # Then
        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["title"], equal_to("Employee Org"))
        assert_that(response.json()["enterprise_id"], equal_to(enterprise_id))
        assert_that(response.json()["default_language"], equal_to("english"))

    @pytest.mark.asyncio
    async def test_given_admin_when_get_then_returns_200(
        self, test_client, test_db, make_authenticated_client
    ):
        # Given
        enterprise_id = "ent_get_admin"
        await _seed_settings(test_db, enterprise_id)
        client = await make_authenticated_client(
            UserRole.ADMIN, enterprise_id=enterprise_id
        )

        # When
        response = await client.get("/org-settings")

        # Then
        assert_that(response.status_code, equal_to(200))

    @pytest.mark.asyncio
    async def test_given_customer_user_when_get_then_returns_403(
        self, test_client, test_db, make_authenticated_client
    ):
        # Given
        enterprise_id = "ent_get_user"
        await _seed_settings(test_db, enterprise_id)
        client = await make_authenticated_client(
            UserRole.USER, enterprise_id=enterprise_id
        )

        # When
        response = await client.get("/org-settings")

        # Then
        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_no_auth_when_get_then_returns_401(self, test_client):
        # When
        response = await test_client.get("/org-settings")

        # Then
        assert_that(response.status_code, equal_to(401))

    # --- PATCH /org-settings ---

    @pytest.mark.asyncio
    async def test_given_owner_when_patch_then_returns_200_with_updated_title(
        self, test_client, test_db, make_authenticated_client
    ):
        # Given
        enterprise_id = "ent_patch_owner"
        await _seed_settings(test_db, enterprise_id, title="Old Title")
        client = await make_authenticated_client(
            UserRole.OWNER, enterprise_id=enterprise_id
        )

        # When
        response = await client.patch("/org-settings", json={"title": "New Title"})

        # Then
        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["title"], equal_to("New Title"))

    @pytest.mark.asyncio
    async def test_given_admin_when_patch_then_returns_200(
        self, test_client, test_db, make_authenticated_client
    ):
        # Given
        enterprise_id = "ent_patch_admin"
        await _seed_settings(test_db, enterprise_id, title="Original")
        client = await make_authenticated_client(
            UserRole.ADMIN, enterprise_id=enterprise_id
        )

        # When
        response = await client.patch("/org-settings", json={"title": "Updated"})

        # Then
        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["title"], equal_to("Updated"))

    @pytest.mark.asyncio
    async def test_given_admin_when_patching_reference_doc_flags_then_returns_200_with_flags(
        self, test_client, test_db, make_authenticated_client
    ):
        enterprise_id = "ent_patch_flags"
        await _seed_settings(test_db, enterprise_id, title="Flags Org")
        client = await make_authenticated_client(
            UserRole.ADMIN, enterprise_id=enterprise_id
        )

        response = await client.patch(
            "/org-settings",
            json={
                "allow_anonymous_reference_docs": True,
                "allow_logged_in_reference_docs": True,
                "allow_reference_highlights": True,
            },
        )

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["allow_anonymous_reference_docs"], equal_to(True))
        assert_that(response.json()["allow_logged_in_reference_docs"], equal_to(True))
        assert_that(response.json()["allow_reference_highlights"], equal_to(True))

    @pytest.mark.asyncio
    async def test_given_admin_when_patching_default_language_then_returns_200_with_language(
        self, test_client, test_db, make_authenticated_client
    ):
        enterprise_id = "ent_patch_language"
        await _seed_settings(test_db, enterprise_id, title="Language Org")
        client = await make_authenticated_client(
            UserRole.ADMIN, enterprise_id=enterprise_id
        )

        response = await client.patch(
            "/org-settings", json={"default_language": "lithuanian"}
        )

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["default_language"], equal_to("lithuanian"))

    @pytest.mark.asyncio
    async def test_given_invalid_default_language_when_patch_then_returns_422(
        self, test_client, test_db, make_authenticated_client
    ):
        enterprise_id = "ent_patch_bad_language"
        await _seed_settings(test_db, enterprise_id)
        client = await make_authenticated_client(
            UserRole.OWNER, enterprise_id=enterprise_id
        )

        response = await client.patch(
            "/org-settings", json={"default_language": "spanish"}
        )

        assert_that(response.status_code, equal_to(422))

    @pytest.mark.asyncio
    async def test_given_employee_when_patch_then_returns_403(
        self, test_client, test_db, make_authenticated_client
    ):
        # Given
        enterprise_id = "ent_patch_employee"
        await _seed_settings(test_db, enterprise_id)
        client = await make_authenticated_client(
            UserRole.EMPLOYEE, enterprise_id=enterprise_id
        )

        # When
        response = await client.patch("/org-settings", json={"title": "Hacked"})

        # Then
        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_empty_title_when_patch_then_returns_422(
        self, test_client, test_db, make_authenticated_client
    ):
        # Given
        enterprise_id = "ent_patch_empty"
        await _seed_settings(test_db, enterprise_id)
        client = await make_authenticated_client(
            UserRole.OWNER, enterprise_id=enterprise_id
        )

        # When
        response = await client.patch("/org-settings", json={"title": ""})

        # Then
        assert_that(response.status_code, equal_to(422))

    @pytest.mark.asyncio
    async def test_given_title_over_100_chars_when_patch_then_returns_422(
        self, test_client, test_db, make_authenticated_client
    ):
        # Given
        enterprise_id = "ent_patch_toolong"
        await _seed_settings(test_db, enterprise_id)
        client = await make_authenticated_client(
            UserRole.OWNER, enterprise_id=enterprise_id
        )

        # When
        response = await client.patch("/org-settings", json={"title": "a" * 101})

        # Then
        assert_that(response.status_code, equal_to(422))
