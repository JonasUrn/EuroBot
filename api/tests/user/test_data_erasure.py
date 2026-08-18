from datetime import UTC, datetime

import pytest
from bson import ObjectId

from app.api.audit.models import AuditAction
from app.api.consent.models import ConsentType
from app.api.consent.repository import CONSENT_COLLECTION_NAME
from app.api.user.models import UserRole
from tests.audit.steps import audit_records_for
from tests.user.data_rights_steps import (
    obtain_erasure_token,
    seed_conversation,
    seed_vault_entry,
)


class TestErasureConfirmation:
    @pytest.mark.asyncio
    async def test_given_no_token_when_erasing_then_rejected(self, anonymous_client):
        response = await anonymous_client.request(
            "DELETE", "/users/me/data", json={"confirmation_token": "not-a-real-token"}
        )
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_given_invalid_token_when_erasing_then_data_survives(
        self, anonymous_client, test_db
    ):
        await seed_conversation(
            test_db,
            user_id=anonymous_client.user.id,
            enterprise_id=anonymous_client.enterprise_id,
            messages=[("user", "still here")],
        )

        await anonymous_client.request(
            "DELETE", "/users/me/data", json={"confirmation_token": "wrong"}
        )

        remaining = await test_db["conversations"].count_documents(
            {"user_id": anonymous_client.user.id}
        )
        assert remaining == 1

    @pytest.mark.asyncio
    async def test_given_token_when_used_twice_then_second_attempt_rejected(
        self, anonymous_client, test_db
    ):
        """
        Single-use is what stops a captured token driving repeated erasures.
        """
        token = await obtain_erasure_token(anonymous_client)

        first = await anonymous_client.request(
            "DELETE", "/users/me/data", json={"confirmation_token": token}
        )
        second = await anonymous_client.request(
            "DELETE", "/users/me/data", json={"confirmation_token": token}
        )

        assert first.status_code == 200
        assert second.status_code in (400, 401)

    @pytest.mark.asyncio
    async def test_given_another_users_token_when_erasing_then_rejected(
        self, anonymous_client, make_authenticated_client, test_db
    ):
        """
        A token is bound to the user it was issued to. Without that, anyone who
        could request a token could confirm someone else's deletion.
        """
        other = await make_authenticated_client(UserRole.USER)
        other_token = await obtain_erasure_token(other)

        await seed_conversation(
            test_db,
            user_id=anonymous_client.user.id,
            enterprise_id=anonymous_client.enterprise_id,
            messages=[("user", "mine")],
        )

        response = await anonymous_client.request(
            "DELETE", "/users/me/data", json={"confirmation_token": other_token}
        )

        assert response.status_code == 400
        remaining = await test_db["conversations"].count_documents(
            {"user_id": anonymous_client.user.id}
        )
        assert remaining == 1


class TestErasureCascade:
    @pytest.mark.asyncio
    async def test_given_data_in_every_store_when_erasing_then_nothing_remains(
        self, anonymous_client, test_db
    ):
        user_id = anonymous_client.user.id
        enterprise_id = anonymous_client.enterprise_id

        conversation_id = await seed_conversation(
            test_db,
            user_id=user_id,
            enterprise_id=enterprise_id,
            messages=[("user", "hello {Email_1}"), ("assistant", "hi")],
        )
        await seed_vault_entry(
            test_db,
            conversation_id=conversation_id,
            enterprise_id=enterprise_id,
            token="{Email_1}",
            value="jonas@example.com",
        )
        await anonymous_client.post(
            "/consent",
            json={"consent_type": ConsentType.CHAT_HISTORY_PERSISTENCE.value},
        )
        await test_db["notifications"].insert_one(
            {
                "user_id": user_id,
                "enterprise_id": enterprise_id,
                "notification_type": "new_message",
                "conversation_id": conversation_id,
                "preview_text": "masked preview",
                "created_at": datetime.now(UTC),
            }
        )

        token = await obtain_erasure_token(anonymous_client)
        response = await anonymous_client.request(
            "DELETE", "/users/me/data", json={"confirmation_token": token}
        )

        assert response.status_code == 200
        assert await test_db["conversations"].count_documents({"user_id": user_id}) == 0
        assert (
            await test_db["chat_messages"].count_documents(
                {"conversation_id": conversation_id}
            )
            == 0
        )
        assert (
            await test_db["pii_token_map"].count_documents(
                {"conversation_id": conversation_id}
            )
            == 0
        )
        assert await test_db["notifications"].count_documents({"user_id": user_id}) == 0
        assert (
            await test_db[CONSENT_COLLECTION_NAME].count_documents({"user_id": user_id})
            == 0
        )
        assert await test_db["users"].count_documents({"_id": ObjectId(user_id)}) == 0

    @pytest.mark.asyncio
    async def test_given_erasure_when_reporting_then_returns_per_collection_counts(
        self, anonymous_client, test_db
    ):
        await seed_conversation(
            test_db,
            user_id=anonymous_client.user.id,
            enterprise_id=anonymous_client.enterprise_id,
            messages=[("user", "a"), ("assistant", "b")],
        )

        token = await obtain_erasure_token(anonymous_client)
        response = await anonymous_client.request(
            "DELETE", "/users/me/data", json={"confirmation_token": token}
        )

        deleted = response.json()["deleted"]
        assert deleted["chat_messages"] == 2
        assert deleted["conversations"] == 1
        assert deleted["users"] == 1

    @pytest.mark.asyncio
    async def test_given_another_users_data_when_erasing_then_it_is_untouched(
        self, anonymous_client, make_authenticated_client, test_db
    ):
        other = await make_authenticated_client(UserRole.USER)
        await seed_conversation(
            test_db,
            user_id=other.user.id,
            enterprise_id=other.enterprise_id,
            messages=[("user", "not mine to delete")],
        )
        await seed_conversation(
            test_db,
            user_id=anonymous_client.user.id,
            enterprise_id=anonymous_client.enterprise_id,
            messages=[("user", "mine")],
        )

        token = await obtain_erasure_token(anonymous_client)
        await anonymous_client.request(
            "DELETE", "/users/me/data", json={"confirmation_token": token}
        )

        assert (
            await test_db["conversations"].count_documents({"user_id": other.user.id})
            == 1
        )


class TestErasureTombstones:
    @pytest.mark.asyncio
    async def test_given_erasure_when_complete_then_audit_trail_survives(
        self, anonymous_client, test_db, audit_db
    ):
        """
        The audit chain outlives the user by design: after an erasure it is the
        only remaining evidence the erasure happened.
        """
        await seed_conversation(
            test_db,
            user_id=anonymous_client.user.id,
            enterprise_id=anonymous_client.enterprise_id,
            messages=[("user", "hello")],
        )

        token = await obtain_erasure_token(anonymous_client)
        await anonymous_client.request(
            "DELETE", "/users/me/data", json={"confirmation_token": token}
        )

        records = await audit_records_for(audit_db, AuditAction.DATA_ERASURE)
        assert records
        summary = records[-1]
        assert summary["resource_type"] == "user"
        assert summary["records_purged"]["conversations"] == 1

    @pytest.mark.asyncio
    async def test_given_tombstone_when_written_then_holds_no_personal_data(
        self, anonymous_client, test_db, audit_db
    ):
        await seed_conversation(
            test_db,
            user_id=anonymous_client.user.id,
            enterprise_id=anonymous_client.enterprise_id,
            messages=[("user", "an unmistakable secret phrase")],
            title="a distinctive title",
        )

        token = await obtain_erasure_token(anonymous_client)
        await anonymous_client.request(
            "DELETE", "/users/me/data", json={"confirmation_token": token}
        )

        records = await audit_records_for(audit_db, AuditAction.DATA_ERASURE)
        serialized = str(records)
        assert "unmistakable secret phrase" not in serialized
        assert "distinctive title" not in serialized

    @pytest.mark.asyncio
    async def test_given_erasure_then_a_tombstone_exists_per_purged_collection(
        self, anonymous_client, test_db, audit_db
    ):
        await seed_conversation(
            test_db,
            user_id=anonymous_client.user.id,
            enterprise_id=anonymous_client.enterprise_id,
            messages=[("user", "hello")],
        )

        token = await obtain_erasure_token(anonymous_client)
        await anonymous_client.request(
            "DELETE", "/users/me/data", json={"confirmation_token": token}
        )

        records = await audit_records_for(audit_db, AuditAction.DATA_ERASURE)
        collection_records = [r for r in records if r["resource_type"] == "collection"]
        purged = {r["resource_id"] for r in collection_records}
        assert {"chat_messages", "conversations", "users"} <= purged
        # The socket counter is operational, not a collection; it belongs only
        # in the summary.
        assert "websockets_closed" not in purged
