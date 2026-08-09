from datetime import UTC, datetime, timedelta

import jwt
import pytest
from hamcrest import assert_that, empty, equal_to, has_entries, is_, is_not

from app.api.audit.models import AuditAction, platform_actor_id
from app.config import config
from tests.audit.steps import audit_records_for

ADMIN_EMAIL = "creator@flowabot.com"


def _admin_token() -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": ADMIN_EMAIL,
            "is_platform_admin": True,
            "exp": int((now + timedelta(minutes=60)).timestamp()),
            "iat": int(now.timestamp()),
        },
        config["admin_jwt_secret_key"],
        algorithm=config["jwt_algorithm"],
    )


class TestCascadeDeleteAuditTrail:
    @pytest.mark.asyncio
    async def test_given_cascade_delete_when_audited_then_one_record_per_collection(
        self, test_client, audit_db, enterprise_id
    ):
        response = await test_client.delete(
            f"/admin/enterprises/{enterprise_id}",
            headers={"Authorization": f"Bearer {_admin_token()}"},
        )

        assert_that(response.status_code, equal_to(200))
        deleted = response.json()["deleted"]
        records = await audit_records_for(
            audit_db, AuditAction.ENTERPRISE_CASCADE_DELETE
        )

        # One per purged collection plus one summary.
        collections = {
            name
            for name in deleted
            if name not in ("websockets_closed", "vector_store_failures")
        }
        per_collection = {
            record["resource_id"]
            for record in records
            if record["resource_type"] == "collection"
        }
        assert_that(per_collection, is_(equal_to(collections)))

        for record in records:
            if record["resource_type"] != "collection":
                continue
            name = record["resource_id"]
            assert_that(record["records_purged"], is_(equal_to({name: deleted[name]})))

    @pytest.mark.asyncio
    async def test_given_cascade_delete_when_audited_then_summary_carries_all_counts(
        self, test_client, audit_db, enterprise_id
    ):
        response = await test_client.delete(
            f"/admin/enterprises/{enterprise_id}",
            headers={"Authorization": f"Bearer {_admin_token()}"},
        )
        deleted = response.json()["deleted"]

        records = await audit_records_for(
            audit_db, AuditAction.ENTERPRISE_CASCADE_DELETE
        )
        summary = [r for r in records if r["resource_type"] == "enterprise"]

        assert_that(summary, is_not(empty()))
        assert_that(
            summary[-1],
            has_entries(
                resource_id=enterprise_id,
                enterprise_id=enterprise_id,
                actor_type="platform_admin",
                actor_id=platform_actor_id(ADMIN_EMAIL),
            ),
        )
        assert_that(summary[-1]["records_purged"], is_(equal_to(deleted)))

    @pytest.mark.asyncio
    async def test_given_cascade_delete_when_audited_then_admin_email_is_not_stored(
        self, test_client, audit_db, enterprise_id
    ):
        await test_client.delete(
            f"/admin/enterprises/{enterprise_id}",
            headers={"Authorization": f"Bearer {_admin_token()}"},
        )

        records = await audit_records_for(
            audit_db, AuditAction.ENTERPRISE_CASCADE_DELETE
        )

        # The admin is identified by a hash, not by their address: an email is
        # personal data and must not enter the log.
        assert_that([r for r in records if ADMIN_EMAIL in str(r)], is_(empty()))

    @pytest.mark.asyncio
    async def test_given_deleted_enterprise_when_reading_log_then_trail_survives(
        self, test_client, audit_db, enterprise_id
    ):
        await test_client.delete(
            f"/admin/enterprises/{enterprise_id}",
            headers={"Authorization": f"Bearer {_admin_token()}"},
        )

        records = await audit_records_for(
            audit_db, AuditAction.ENTERPRISE_CASCADE_DELETE
        )

        # The tenant's chain outlives the tenant by design -- it is the only
        # remaining evidence the erasure happened.
        assert_that(records, is_not(empty()))
