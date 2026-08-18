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


class TestPublicLanguageProjection:
    """
    The projection bug this epic fixes.

    `OrgSettingsRepository.get_all` used to project only
    `{enterprise_id, title, logo}`, so `list_all()` fell back to English for
    every organisation -- and the widget reads its language from exactly this
    call. The result was English chrome around a Lithuanian bot, because the
    reply language is resolved from the full document elsewhere.
    """

    @pytest.mark.asyncio
    async def test_given_non_default_language_when_calling_public_then_returns_it(
        self, test_client, test_db
    ):
        data = (
            OrgSettingsDataBuilder()
            .with_enterprise_id("ent_pub_lt")
            .with_title("Lithuanian Org")
            .with_default_language("lt")
            .with_enabled_languages(["lt", "en"])
            .build()
        )
        await test_db["enterprise_settings"].insert_one(data)

        response = await test_client.get("/org-settings/public")

        assert_that(response.status_code, equal_to(200))
        item = next(i for i in response.json() if i["enterprise_id"] == "ent_pub_lt")
        assert_that(item["default_language"], equal_to("lt"))
        assert_that(item["enabled_languages"], equal_to(["lt", "en"]))

    @pytest.mark.asyncio
    async def test_given_legacy_language_document_when_calling_public_then_normalizes(
        self, test_client, test_db
    ):
        """No migration script exists: pre-registry documents hold the long
        names and must read back as codes."""
        data = (
            OrgSettingsDataBuilder()
            .with_enterprise_id("ent_pub_legacy")
            .with_title("Legacy Org")
            .with_default_language("lithuanian")
            .build()
        )
        data.pop("enabled_languages")
        await test_db["enterprise_settings"].insert_one(data)

        response = await test_client.get("/org-settings/public")

        item = next(
            i for i in response.json() if i["enterprise_id"] == "ent_pub_legacy"
        )
        assert_that(item["default_language"], equal_to("lt"))
        # An org with no stored list has exactly one working language: its own
        # default. Defaulting to ["en"] would claim it supports English.
        assert_that(item["enabled_languages"], equal_to(["lt"]))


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
            equal_to(
                {
                    "enterprise_id",
                    "title",
                    "logo",
                    "default_language",
                    "enabled_languages",
                    "escalation_mode",
                }
            ),
        )
        assert_that(items[0]["default_language"], equal_to("en"))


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
        assert_that(response.json()["default_language"], equal_to("en"))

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
            "/org-settings",
            json={"default_language": "lt", "enabled_languages": ["en", "lt"]},
        )

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["default_language"], equal_to("lt"))

    @pytest.mark.asyncio
    async def test_given_default_outside_enabled_list_when_patch_then_returns_400(
        self, test_client, test_db, make_authenticated_client
    ):
        await _seed_settings(test_db, "ent_lang_invariant")
        client = await make_authenticated_client(
            UserRole.ADMIN, enterprise_id="ent_lang_invariant"
        )

        response = await client.patch(
            "/org-settings",
            json={"default_language": "lt", "enabled_languages": ["en"]},
        )

        assert_that(response.status_code, equal_to(422))

    @pytest.mark.asyncio
    async def test_given_enabled_list_narrowed_away_from_stored_default_then_400(
        self, test_client, test_db, make_authenticated_client
    ):
        """The case the model validator cannot see: only `enabled_languages` is
        patched, and it excludes the default already stored."""
        data = (
            OrgSettingsDataBuilder()
            .with_enterprise_id("ent_lang_narrow")
            .with_default_language("lt")
            .with_enabled_languages(["en", "lt"])
            .build()
        )
        await test_db["enterprise_settings"].insert_one(data)
        client = await make_authenticated_client(
            UserRole.ADMIN, enterprise_id="ent_lang_narrow"
        )

        response = await client.patch(
            "/org-settings", json={"enabled_languages": ["en"]}
        )

        assert_that(response.status_code, equal_to(400))

    @pytest.mark.asyncio
    async def test_given_enabled_languages_when_patch_then_deduped_and_normalized(
        self, test_client, test_db, make_authenticated_client
    ):
        await _seed_settings(test_db, "ent_lang_dedupe")
        client = await make_authenticated_client(
            UserRole.ADMIN, enterprise_id="ent_lang_dedupe"
        )

        response = await client.patch(
            "/org-settings",
            json={
                "default_language": "en",
                "enabled_languages": ["english", "lt", "en"],
            },
        )

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["enabled_languages"], equal_to(["en", "lt"]))

    @pytest.mark.asyncio
    async def test_given_unregistered_language_when_patch_then_returns_422(
        self, test_client, test_db, make_authenticated_client
    ):
        await _seed_settings(test_db, "ent_lang_unknown")
        client = await make_authenticated_client(
            UserRole.ADMIN, enterprise_id="ent_lang_unknown"
        )

        response = await client.patch(
            "/org-settings", json={"enabled_languages": ["en", "pl"]}
        )

        assert_that(response.status_code, equal_to(422))

    @pytest.mark.asyncio
    async def test_given_ai_only_without_fallback_messages_then_returns_400(
        self, test_client, test_db, make_authenticated_client
    ):
        """
        D3, the compliance gate. AI-only mode with no fallback copy is a dead
        end: the assistant cannot answer and offers no route onward. Made
        structurally impossible rather than left to whoever fills in the form.
        """
        await _seed_settings(test_db, "ent_ai_only_bare")
        client = await make_authenticated_client(
            UserRole.ADMIN, enterprise_id="ent_ai_only_bare"
        )

        response = await client.patch(
            "/org-settings", json={"escalation_mode": "ai_only"}
        )

        assert_that(response.status_code, equal_to(400))

    @pytest.mark.asyncio
    async def test_given_ai_only_with_every_message_then_saves(
        self, test_client, test_db, make_authenticated_client
    ):
        data = (
            OrgSettingsDataBuilder()
            .with_enterprise_id("ent_ai_only_ok")
            .with_enabled_languages(["en", "lt"])
            .build()
        )
        await test_db["enterprise_settings"].insert_one(data)
        client = await make_authenticated_client(
            UserRole.ADMIN, enterprise_id="ent_ai_only_ok"
        )

        response = await client.patch(
            "/org-settings",
            json={
                "escalation_mode": "ai_only",
                "fallback_messages": {"en": "We will email you.", "lt": "Parašysime."},
            },
        )

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["escalation_mode"], equal_to("ai_only"))

    @pytest.mark.asyncio
    async def test_given_ai_only_when_enabling_a_language_without_a_message_then_400(
        self, test_client, test_db, make_authenticated_client
    ):
        """Intended: enabling a new language while already AI-only blocks the
        save until its fallback message is written."""
        data = (
            OrgSettingsDataBuilder()
            .with_enterprise_id("ent_ai_only_newlang")
            .with_enabled_languages(["en"])
            .with_escalation_mode("ai_only")
            .with_fallback_messages({"en": "We will email you."})
            .build()
        )
        await test_db["enterprise_settings"].insert_one(data)
        client = await make_authenticated_client(
            UserRole.ADMIN, enterprise_id="ent_ai_only_newlang"
        )

        response = await client.patch(
            "/org-settings", json={"enabled_languages": ["en", "lt"]}
        )

        assert_that(response.status_code, equal_to(400))

    @pytest.mark.asyncio
    async def test_given_blank_fallback_message_then_does_not_satisfy_the_gate(
        self, test_client, test_db, make_authenticated_client
    ):
        await _seed_settings(test_db, "ent_ai_only_blank")
        client = await make_authenticated_client(
            UserRole.ADMIN, enterprise_id="ent_ai_only_blank"
        )

        response = await client.patch(
            "/org-settings",
            json={"escalation_mode": "ai_only", "fallback_messages": {"en": "   "}},
        )

        assert_that(response.status_code, equal_to(400))

    @pytest.mark.asyncio
    async def test_given_legacy_settings_then_escalation_mode_defaults_to_handoff(
        self, test_client, test_db, make_authenticated_client
    ):
        """No migration: an org created before this field existed keeps
        behaving exactly as it did."""
        data = OrgSettingsDataBuilder().with_enterprise_id("ent_legacy_mode").build()
        data.pop("escalation_mode", None)
        await test_db["enterprise_settings"].insert_one(data)
        client = await make_authenticated_client(
            UserRole.ADMIN, enterprise_id="ent_legacy_mode"
        )

        response = await client.get("/org-settings")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["escalation_mode"], equal_to("human_handoff"))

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
