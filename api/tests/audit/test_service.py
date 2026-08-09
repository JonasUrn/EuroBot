import asyncio

import pytest
import pytest_asyncio
from hamcrest import assert_that, contains_string, equal_to, is_, none

from app.api.audit.models import (
    GENESIS_HASH,
    PLATFORM_CHAIN_ID,
    AuditAction,
    AuditActorType,
    AuditResourceType,
    AuditStatus,
)
from app.api.audit.repository import AUDIT_COLLECTION_NAME, AuditRepository
from app.api.audit.service import AuditService
from app.api.infrastructure.indexes import ensure_audit_indexes

ENTERPRISE_ID = "ent_audit_1"


@pytest_asyncio.fixture
async def audit_service(audit_db) -> AuditService:
    await ensure_audit_indexes(audit_db)
    return AuditService(AuditRepository(audit_db))


async def _record_documents(service: AuditService, count: int) -> None:
    for index in range(count):
        await service.record(
            action=AuditAction.DOCUMENT_UPLOAD,
            resource_type=AuditResourceType.DOCUMENT,
            actor_id="user_1",
            actor_type=AuditActorType.USER,
            resource_id=f"doc_{index}",
            enterprise_id=ENTERPRISE_ID,
        )


class TestHashChain:
    @pytest.mark.asyncio
    async def test_given_first_record_when_recorded_then_starts_from_genesis(
        self, audit_service
    ):
        record = await audit_service.record(
            action=AuditAction.AUTH_LOGIN,
            resource_type=AuditResourceType.USER,
            enterprise_id=ENTERPRISE_ID,
        )

        assert_that(record.seq, is_(equal_to(1)))
        assert_that(record.prev_hash, is_(equal_to(GENESIS_HASH)))

    @pytest.mark.asyncio
    async def test_given_several_records_when_verifying_then_chain_is_valid(
        self, audit_service
    ):
        await _record_documents(audit_service, 5)

        result = await audit_service.verify_chain(ENTERPRISE_ID)

        assert_that(result.valid, is_(True))
        assert_that(result.records_checked, is_(equal_to(5)))
        assert_that(result.broken_at_seq, is_(none()))

    @pytest.mark.asyncio
    async def test_given_edited_record_when_verifying_then_reports_break_at_that_seq(
        self, audit_service, audit_db
    ):
        await _record_documents(audit_service, 5)

        # Tampering that the application itself cannot do, but a DB admin can.
        await audit_db[AUDIT_COLLECTION_NAME].update_one(
            {"chain_id": ENTERPRISE_ID, "seq": 3},
            {"$set": {"action": str(AuditAction.DOCUMENT_READ)}},
        )

        result = await audit_service.verify_chain(ENTERPRISE_ID)

        assert_that(result.valid, is_(False))
        assert_that(result.broken_at_seq, is_(equal_to(3)))
        assert_that(result.reason, contains_string("stored hash"))

    @pytest.mark.asyncio
    async def test_given_removed_record_when_verifying_then_reports_the_gap(
        self, audit_service, audit_db
    ):
        await _record_documents(audit_service, 5)

        await audit_db[AUDIT_COLLECTION_NAME].delete_one(
            {"chain_id": ENTERPRISE_ID, "seq": 2}
        )

        result = await audit_service.verify_chain(ENTERPRISE_ID)

        assert_that(result.valid, is_(False))
        assert_that(result.broken_at_seq, is_(equal_to(3)))
        assert_that(result.reason, contains_string("expected seq 2"))

    @pytest.mark.asyncio
    async def test_given_untouched_chain_when_reread_then_hash_survives_mongo_roundtrip(
        self, audit_service
    ):
        # BSON truncates datetimes to milliseconds and Motor returns them naive.
        # If the hash covered the raw datetime, every record would fail
        # verification immediately after being written.
        await _record_documents(audit_service, 2)

        result = await audit_service.verify_chain(ENTERPRISE_ID)

        assert_that(result.valid, is_(True))


class TestConcurrentAppends:
    @pytest.mark.asyncio
    async def test_given_concurrent_records_when_appended_then_seqs_are_contiguous(
        self, audit_service
    ):
        # The unique (chain_id, seq) index makes racing writers collide and
        # retry rather than fork the chain into two records with the same seq.
        await asyncio.gather(
            *[
                audit_service.record(
                    action=AuditAction.DOCUMENT_READ,
                    resource_type=AuditResourceType.DOCUMENT,
                    resource_id=f"doc_{index}",
                    enterprise_id=ENTERPRISE_ID,
                )
                for index in range(5)
            ]
        )

        result = await audit_service.verify_chain(ENTERPRISE_ID)
        records = await audit_service.repository.iter_chain(ENTERPRISE_ID)

        assert_that(result.valid, is_(True))
        assert_that([r["seq"] for r in records], is_(equal_to([1, 2, 3, 4, 5])))


class TestChainScoping:
    @pytest.mark.asyncio
    async def test_given_two_tenants_when_recording_then_chains_are_independent(
        self, audit_service
    ):
        await audit_service.record(
            action=AuditAction.DOCUMENT_UPLOAD,
            resource_type=AuditResourceType.DOCUMENT,
            enterprise_id="ent_a",
        )
        record_b = await audit_service.record(
            action=AuditAction.DOCUMENT_UPLOAD,
            resource_type=AuditResourceType.DOCUMENT,
            enterprise_id="ent_b",
        )

        # Tenant B's first record is seq 1 of its own chain, not seq 2 overall.
        assert_that(record_b.seq, is_(equal_to(1)))
        assert_that(record_b.prev_hash, is_(equal_to(GENESIS_HASH)))

    @pytest.mark.asyncio
    async def test_given_no_enterprise_when_recording_then_uses_platform_chain(
        self, audit_service
    ):
        record = await audit_service.record(
            action=AuditAction.AUTH_LOGIN,
            resource_type=AuditResourceType.USER,
            status=AuditStatus.FAILURE,
        )

        assert_that(record.chain_id, is_(equal_to(PLATFORM_CHAIN_ID)))
        assert_that(record.enterprise_id, is_(none()))


class TestRecordSafe:
    @pytest.mark.asyncio
    async def test_given_failing_write_when_record_safe_then_swallows_and_logs(
        self, audit_service, caplog
    ):
        async def explode(*args, **kwargs):
            raise RuntimeError("audit store unavailable: user_1@example.com")

        audit_service.repository.get_last = explode

        with caplog.at_level("ERROR"):
            await audit_service.record_safe(
                action=AuditAction.AUTH_LOGIN,
                resource_type=AuditResourceType.USER,
                enterprise_id=ENTERPRISE_ID,
            )

        logged = " ".join(record.getMessage() for record in caplog.records)
        assert_that(logged, contains_string("RuntimeError"))
        # The exception text is not logged, only its type -- it can carry data
        # from the operation that failed.
        assert_that("example.com" in logged, is_(False))

    @pytest.mark.asyncio
    async def test_given_failing_write_when_record_then_raises(self, audit_service):
        async def explode(*args, **kwargs):
            raise RuntimeError("audit store unavailable")

        audit_service.repository.get_last = explode

        with pytest.raises(RuntimeError):
            await audit_service.record(
                action=AuditAction.DOCUMENT_DELETE,
                resource_type=AuditResourceType.DOCUMENT,
                enterprise_id=ENTERPRISE_ID,
            )
