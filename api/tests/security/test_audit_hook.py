from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from hamcrest import assert_that, equal_to, has_length, is_

from app.api.audit.models import (
    AuditAction,
    AuditActorType,
    AuditResourceType,
    AuditStatus,
)
from app.api.audit.repository import AuditRepository
from app.api.audit.service import AuditService
from app.api.infrastructure.indexes import ensure_audit_indexes
from app.api.security.alerting import OutboxAlerter
from app.api.security.repository import SecurityIncidentRepository
from app.api.security.service import SecurityIncidentService, detector
from tests.security.steps import ENTERPRISE_ID, incidents_in


@pytest.fixture(autouse=True)
def reset_detector():
    detector._events.clear()
    detector._alerted_at.clear()
    yield
    detector._events.clear()
    detector._alerted_at.clear()


@pytest_asyncio.fixture
async def wired_audit_service(audit_db, test_db) -> AuditService:
    await ensure_audit_indexes(audit_db)
    security = SecurityIncidentService(
        SecurityIncidentRepository(test_db), AuditRepository(audit_db), OutboxAlerter()
    )
    return AuditService(AuditRepository(audit_db), security)


class TestDetectionHook:
    @pytest.mark.asyncio
    async def test_given_cross_tenant_record_when_audited_then_incident_opens(
        self, wired_audit_service, test_db
    ):
        # The seam between Task F2 and Task E1: the authorization helper writes
        # this audit action, and the detector escalates a single occurrence.
        await wired_audit_service.record(
            action=AuditAction.ACCESS_CROSS_TENANT_DENIED,
            resource_type=AuditResourceType.DOCUMENT,
            actor_id="actor_1",
            actor_type=AuditActorType.USER,
            resource_id="doc_1",
            enterprise_id=ENTERPRISE_ID,
            status=AuditStatus.FAILURE,
        )

        assert_that(await incidents_in(test_db), has_length(1))

    @pytest.mark.asyncio
    async def test_given_no_security_service_when_audited_then_still_records(
        self, audit_db
    ):
        # AuditService is constructed bare in several existing tests and the
        # detector must stay optional.
        await ensure_audit_indexes(audit_db)
        service = AuditService(AuditRepository(audit_db))

        record = await service.record(
            action=AuditAction.AUTH_LOGIN,
            resource_type=AuditResourceType.USER,
            enterprise_id=ENTERPRISE_ID,
        )

        assert_that(record.seq, is_(equal_to(1)))

    @pytest.mark.asyncio
    async def test_given_detector_raises_when_audited_then_audit_still_succeeds(
        self, audit_db
    ):
        # `record` is used on the erasure and delete paths precisely so a failure
        # aborts the request. A detector bug must never turn "could not evaluate
        # a heuristic" into "the user's erasure failed".
        await ensure_audit_indexes(audit_db)
        exploding = MagicMock()
        exploding.evaluate = AsyncMock(side_effect=RuntimeError("detector is broken"))
        service = AuditService(AuditRepository(audit_db), exploding)

        record = await service.record(
            action=AuditAction.DATA_ERASURE,
            resource_type=AuditResourceType.USER,
            enterprise_id=ENTERPRISE_ID,
            records_purged={"chat_messages": 3},
        )

        assert_that(record.seq, is_(equal_to(1)))
        exploding.evaluate.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_given_detector_raises_then_chain_stays_verifiable(self, audit_db):
        await ensure_audit_indexes(audit_db)
        exploding = MagicMock()
        exploding.evaluate = AsyncMock(side_effect=RuntimeError("detector is broken"))
        service = AuditService(AuditRepository(audit_db), exploding)

        for _ in range(3):
            await service.record(
                action=AuditAction.DOCUMENT_READ,
                resource_type=AuditResourceType.DOCUMENT,
                enterprise_id=ENTERPRISE_ID,
            )

        result = await service.verify_chain(ENTERPRISE_ID)
        assert_that(result.valid, is_(equal_to(True)))
        assert_that(result.records_checked, is_(equal_to(3)))
