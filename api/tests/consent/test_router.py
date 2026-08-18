from datetime import UTC, datetime, timedelta

import pytest

from app.api.audit.models import AuditAction
from app.api.consent.models import ConsentType
from app.api.consent.repository import CONSENT_COLLECTION_NAME
from app.config import config
from tests.audit.steps import audit_records_for


class TestGiveConsent:
    @pytest.mark.asyncio
    async def test_given_anonymous_user_when_consenting_then_records_policy_version(
        self, anonymous_client, test_db
    ):
        response = await anonymous_client.post(
            "/consent",
            json={"consent_type": ConsentType.CHAT_HISTORY_PERSISTENCE.value},
        )

        assert response.status_code == 201
        body = response.json()
        assert body["policy_version"] == config["privacy_policy_version"]
        assert body["withdrawn_at"] is None

        stored = await test_db[CONSENT_COLLECTION_NAME].find_one(
            {"user_id": anonymous_client.user.id}
        )
        assert stored is not None
        assert stored["enterprise_id"] == anonymous_client.enterprise_id

    @pytest.mark.asyncio
    async def test_given_consent_record_when_stored_then_holds_no_content_fields(
        self, anonymous_client, test_db
    ):
        """
        A consent record is evidence about processing, not a place to
        accumulate data about the person. The model forbids extras; this
        asserts what actually lands in Mongo.
        """
        await anonymous_client.post(
            "/consent",
            json={"consent_type": ConsentType.CHAT_HISTORY_PERSISTENCE.value},
        )

        stored = await test_db[CONSENT_COLLECTION_NAME].find_one(
            {"user_id": anonymous_client.user.id}
        )
        assert set(stored.keys()) == {
            "_id",
            "user_id",
            "enterprise_id",
            "consent_type",
            "policy_version",
            "consent_given_at",
            "withdrawn_at",
            "created_at",
        }

    @pytest.mark.asyncio
    async def test_given_same_policy_version_when_consenting_twice_then_one_record(
        self, anonymous_client, test_db
    ):
        """
        The widget re-posts its own state on load. That is a replay, not a
        second decision, and duplicating it would leave two 'active' rows.
        """
        payload = {"consent_type": ConsentType.CHAT_HISTORY_PERSISTENCE.value}
        await anonymous_client.post("/consent", json=payload)
        await anonymous_client.post("/consent", json=payload)

        count = await test_db[CONSENT_COLLECTION_NAME].count_documents(
            {"user_id": anonymous_client.user.id}
        )
        assert count == 1

    @pytest.mark.asyncio
    async def test_given_new_policy_version_when_consenting_then_records_again(
        self, anonymous_client, test_db
    ):
        payload = {"consent_type": ConsentType.CHAT_HISTORY_PERSISTENCE.value}
        await anonymous_client.post("/consent", json=payload)

        original = config.values["privacy_policy_version"]
        config.values["privacy_policy_version"] = "2099-01-01"
        try:
            await anonymous_client.post("/consent", json=payload)
        finally:
            config.values["privacy_policy_version"] = original

        count = await test_db[CONSENT_COLLECTION_NAME].count_documents(
            {"user_id": anonymous_client.user.id}
        )
        assert count == 2

    @pytest.mark.asyncio
    async def test_given_consent_when_given_then_writes_audit_record(
        self, anonymous_client, audit_db
    ):
        await anonymous_client.post(
            "/consent",
            json={"consent_type": ConsentType.CHAT_HISTORY_PERSISTENCE.value},
        )

        records = await audit_records_for(audit_db, AuditAction.CONSENT_GIVEN)
        assert len(records) == 1
        assert records[0]["actor_id"] == anonymous_client.user.id
        assert records[0]["actor_type"] == "anonymous"


class TestWithdrawConsent:
    @pytest.mark.asyncio
    async def test_given_active_consent_when_withdrawing_then_stamps_record(
        self, anonymous_client, test_db
    ):
        await anonymous_client.post(
            "/consent",
            json={"consent_type": ConsentType.CHAT_HISTORY_PERSISTENCE.value},
        )

        response = await anonymous_client.delete(
            f"/consent/{ConsentType.CHAT_HISTORY_PERSISTENCE.value}"
        )

        assert response.status_code == 204
        stored = await test_db[CONSENT_COLLECTION_NAME].find_one(
            {"user_id": anonymous_client.user.id}
        )
        assert stored["withdrawn_at"] is not None

    @pytest.mark.asyncio
    async def test_given_browser_session_when_withdrawing_then_revokes_it_serverside(
        self, anonymous_client, test_db
    ):
        """
        The load-bearing one. Withdrawal has to stop the processing, not just
        record that it should stop -- a resume credential that still works
        after withdrawal is exactly the no-op toggle the task warns about.
        """
        await test_db["anonymous_browser_sessions"].insert_one(
            {
                "user_id": anonymous_client.user.id,
                "enterprise_id": anonymous_client.enterprise_id,
                "token_hash": "hash_under_test",
                "expires_at": datetime.now(UTC) + timedelta(days=30),
                "revoked_at": None,
            }
        )

        await anonymous_client.delete(
            f"/consent/{ConsentType.CHAT_HISTORY_PERSISTENCE.value}"
        )

        session = await test_db["anonymous_browser_sessions"].find_one(
            {"token_hash": "hash_under_test"}
        )
        assert session["revoked_at"] is not None

    @pytest.mark.asyncio
    async def test_given_no_consent_when_withdrawing_then_still_succeeds(
        self, anonymous_client
    ):
        """
        Idempotent on purpose: a user withdrawing twice should not be told
        their data is still being processed when it is not.
        """
        response = await anonymous_client.delete(
            f"/consent/{ConsentType.CHAT_HISTORY_PERSISTENCE.value}"
        )
        assert response.status_code == 204

    @pytest.mark.asyncio
    async def test_given_withdrawal_then_writes_audit_record(
        self, anonymous_client, audit_db
    ):
        await anonymous_client.delete(
            f"/consent/{ConsentType.CHAT_HISTORY_PERSISTENCE.value}"
        )

        records = await audit_records_for(audit_db, AuditAction.CONSENT_WITHDRAWN)
        assert len(records) == 1
        assert records[0]["resource_id"] == (ConsentType.CHAT_HISTORY_PERSISTENCE.value)


class TestListConsents:
    @pytest.mark.asyncio
    async def test_given_other_users_consent_when_listing_then_not_returned(
        self, anonymous_client, make_authenticated_client, test_db
    ):
        from app.api.user.models import UserRole

        other = await make_authenticated_client(UserRole.USER)
        await other.post(
            "/consent",
            json={"consent_type": ConsentType.CHAT_HISTORY_PERSISTENCE.value},
        )

        response = await anonymous_client.get("/consent")

        assert response.status_code == 200
        assert response.json() == []

    @pytest.mark.asyncio
    async def test_given_unauthenticated_when_listing_then_rejected(self, test_client):
        response = await test_client.get("/consent")
        assert response.status_code == 401
