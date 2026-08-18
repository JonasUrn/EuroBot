import pytest

from app.api.audit.models import AuditAction
from app.api.consent.models import ConsentType
from app.api.user.models import UserRole
from tests.audit.steps import audit_records_for
from tests.user.data_rights_steps import seed_conversation, seed_vault_entry


class TestDataExport:
    @pytest.mark.asyncio
    async def test_given_conversations_when_exporting_then_includes_every_store(
        self, anonymous_client, test_db
    ):
        await seed_conversation(
            test_db,
            user_id=anonymous_client.user.id,
            enterprise_id=anonymous_client.enterprise_id,
            messages=[("user", "hello"), ("assistant", "hi there")],
        )
        await anonymous_client.post(
            "/consent",
            json={"consent_type": ConsentType.CHAT_HISTORY_PERSISTENCE.value},
        )

        response = await anonymous_client.get("/users/me/export")

        assert response.status_code == 200
        body = response.json()
        assert body["profile"]["id"] == anonymous_client.user.id
        assert len(body["conversations"]) == 1
        assert len(body["conversations"][0]["messages"]) == 2
        assert len(body["consents"]) == 1
        assert body["policy_version"]

    @pytest.mark.asyncio
    async def test_given_masked_transcript_when_exporting_then_values_are_hydrated(
        self, anonymous_client, test_db
    ):
        """
        Messages are stored masked. An export that handed the subject back
        `{Email_1}` would not be their data in any useful sense.
        """
        conversation_id = await seed_conversation(
            test_db,
            user_id=anonymous_client.user.id,
            enterprise_id=anonymous_client.enterprise_id,
            messages=[("user", "my address is {Email_1}")],
        )
        await seed_vault_entry(
            test_db,
            conversation_id=conversation_id,
            enterprise_id=anonymous_client.enterprise_id,
            token="{Email_1}",
            value="jonas@example.com",
        )

        response = await anonymous_client.get("/users/me/export")

        content = response.json()["conversations"][0]["messages"][0]["content"]
        assert content == "my address is jonas@example.com"
        assert "{Email_1}" not in content

    @pytest.mark.asyncio
    async def test_given_assistant_message_when_exporting_then_marked_ai_generated(
        self, anonymous_client, test_db
    ):
        """Art. 50(2) groundwork: an exported transcript says which turns a machine wrote."""
        await seed_conversation(
            test_db,
            user_id=anonymous_client.user.id,
            enterprise_id=anonymous_client.enterprise_id,
            messages=[("user", "question"), ("assistant", "answer")],
        )

        response = await anonymous_client.get("/users/me/export")

        messages = response.json()["conversations"][0]["messages"]
        by_role = {message["role"]: message["ai_generated"] for message in messages}
        assert by_role == {"user": False, "assistant": True}

    @pytest.mark.asyncio
    async def test_given_another_users_data_when_exporting_then_not_included(
        self, anonymous_client, make_authenticated_client, test_db
    ):
        other = await make_authenticated_client(UserRole.USER)
        await seed_conversation(
            test_db,
            user_id=other.user.id,
            enterprise_id=other.enterprise_id,
            messages=[("user", "someone else's secret")],
            title="Not yours",
        )
        await seed_conversation(
            test_db,
            user_id=anonymous_client.user.id,
            enterprise_id=anonymous_client.enterprise_id,
            messages=[("user", "mine")],
            title="Mine",
        )

        response = await anonymous_client.get("/users/me/export")

        titles = [c["title"] for c in response.json()["conversations"]]
        assert titles == ["Mine"]
        assert "someone else's secret" not in response.text

    @pytest.mark.asyncio
    async def test_given_export_when_requested_then_audits_read_and_rehydration(
        self, anonymous_client, audit_db, test_db
    ):
        await seed_conversation(
            test_db,
            user_id=anonymous_client.user.id,
            enterprise_id=anonymous_client.enterprise_id,
            messages=[("user", "hello")],
        )

        await anonymous_client.get("/users/me/export")

        exports = await audit_records_for(audit_db, AuditAction.DATA_EXPORT)
        rehydrations = await audit_records_for(audit_db, AuditAction.PII_REHYDRATE)
        assert len(exports) == 1
        assert len(rehydrations) == 1
        assert exports[0]["actor_id"] == anonymous_client.user.id

    @pytest.mark.asyncio
    async def test_given_audit_record_when_exporting_then_holds_no_message_text(
        self, anonymous_client, audit_db, test_db
    ):
        await seed_conversation(
            test_db,
            user_id=anonymous_client.user.id,
            enterprise_id=anonymous_client.enterprise_id,
            messages=[("user", "a very distinctive secret phrase")],
        )

        await anonymous_client.get("/users/me/export")

        records = await audit_records_for(audit_db, AuditAction.DATA_EXPORT)
        assert "distinctive secret phrase" not in str(records)

    @pytest.mark.asyncio
    async def test_given_unauthenticated_when_exporting_then_rejected(
        self, test_client
    ):
        response = await test_client.get("/users/me/export")
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_given_me_route_when_exporting_then_not_shadowed_by_user_lookup(
        self, anonymous_client, test_db
    ):
        """
        `/users/me/export` is declared above `/users/{user_id}`. If that order
        ever changes, "me" is read as a user id and this returns 403/404
        instead of an export.
        """
        response = await anonymous_client.get("/users/me/export")
        assert response.status_code == 200
        assert "profile" in response.json()
