import json

import pytest
from hamcrest import (
    assert_that,
    empty,
    equal_to,
    greater_than_or_equal_to,
    has_entries,
    is_,
)

from app.api.audit.models import AuditAction, AuditRecord
from tests.audit.steps import all_audit_records, audit_records_for

# Deliberately PII-shaped: if any of these strings reaches the audit log, the
# log itself becomes personal data and the whole design fails.
PII_FILENAME = "jonas-urnezius-39001011234.txt"
PII_CONTENT = (
    b"Jonas Urnezius, personal code 39001011234, "
    b"IBAN LT121000011101001000, jonas@example.com"
)

PII_NEEDLES = (
    "jonas",
    "urnezius",
    "39001011234",
    "lt121000011101001000",
    "example.com",
    ".txt",
)

ALLOWED_FIELDS = set(AuditRecord.model_fields)


def _pii_in(record: dict) -> list[str]:
    serialised = json.dumps(record, default=str).lower()
    return [needle for needle in PII_NEEDLES if needle in serialised]


class TestDeletionTombstones:
    @pytest.mark.asyncio
    async def test_given_deleted_document_when_audited_then_writes_a_tombstone(
        self, employee_client, audit_db
    ):
        upload = await employee_client.post(
            "/documents", files={"file": (PII_FILENAME, PII_CONTENT, "text/plain")}
        )
        document_id = upload.json()["id"]

        response = await employee_client.delete(f"/documents/{document_id}")

        assert_that(response.status_code, equal_to(204))
        tombstones = await audit_records_for(audit_db, AuditAction.DOCUMENT_DELETE)
        assert_that(len(tombstones), greater_than_or_equal_to(1))
        assert_that(
            tombstones[-1],
            has_entries(
                resource_id=document_id,
                enterprise_id=employee_client.enterprise_id,
                status="success",
                actor_id=employee_client.user.id,
            ),
        )
        assert_that(tombstones[-1]["records_purged"], has_entries(documents=1))

    @pytest.mark.asyncio
    async def test_given_pii_laden_document_when_audited_then_log_contains_no_pii(
        self, employee_client, audit_db
    ):
        upload = await employee_client.post(
            "/documents", files={"file": (PII_FILENAME, PII_CONTENT, "text/plain")}
        )
        document_id = upload.json()["id"]
        await employee_client.get(f"/documents/{document_id}")
        await employee_client.delete(f"/documents/{document_id}")

        records = await all_audit_records(audit_db)

        assert_that(len(records), greater_than_or_equal_to(3))
        leaked = {
            record["action"]: found for record in records if (found := _pii_in(record))
        }
        assert_that(leaked, is_(equal_to({})))

    @pytest.mark.asyncio
    async def test_given_any_record_when_written_then_fields_are_the_allowlist(
        self, employee_client, audit_db
    ):
        upload = await employee_client.post(
            "/documents", files={"file": (PII_FILENAME, PII_CONTENT, "text/plain")}
        )
        await employee_client.delete(f"/documents/{upload.json()['id']}")

        records = await all_audit_records(audit_db)

        for record in records:
            assert_that(set(record) - ALLOWED_FIELDS, is_(empty()))

    @pytest.mark.asyncio
    async def test_given_deleted_conversation_when_audited_then_counts_what_was_purged(
        self, user_client, audit_db
    ):
        created = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = created.json()["id"]

        response = await user_client.delete(f"/conversations/{conversation_id}")

        assert_that(response.status_code, equal_to(204))
        tombstones = await audit_records_for(audit_db, AuditAction.CONVERSATION_DELETE)
        assert_that(
            tombstones[-1],
            has_entries(
                resource_id=conversation_id,
                status="success",
                actor_id=user_client.user.id,
            ),
        )
        purged = tombstones[-1]["records_purged"]
        assert_that(purged["conversations"], is_(equal_to(1)))
        # The greeting message is written on conversation creation, so the
        # tombstone must account for at least it.
        assert_that(purged["chat_messages"], greater_than_or_equal_to(1))
