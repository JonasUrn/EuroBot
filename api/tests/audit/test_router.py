import pytest
from hamcrest import assert_that, empty, equal_to, greater_than_or_equal_to, is_

from app.api.audit.models import AuditAction, AuditResourceType
from app.api.audit.repository import AuditRepository
from app.api.audit.service import AuditService
from app.api.user.models import UserRole

OTHER_ENTERPRISE_ID = "ent_someone_else"


async def _seed(audit_db, enterprise_id: str, count: int = 2) -> None:
    service = AuditService(AuditRepository(audit_db))
    for index in range(count):
        await service.record(
            action=AuditAction.DOCUMENT_READ,
            resource_type=AuditResourceType.DOCUMENT,
            resource_id=f"doc_{index}",
            enterprise_id=enterprise_id,
        )


class TestAuditLogAccess:
    @pytest.mark.asyncio
    async def test_given_owner_when_reading_then_returns_own_records(
        self, make_authenticated_client, audit_db, enterprise_id
    ):
        owner = await make_authenticated_client(UserRole.OWNER)
        await _seed(audit_db, enterprise_id, count=3)

        response = await owner.get("/audit-log")

        assert_that(response.status_code, equal_to(200))
        assert_that(len(response.json()["items"]), greater_than_or_equal_to(3))

    @pytest.mark.asyncio
    async def test_given_other_tenants_records_when_owner_reads_then_they_are_absent(
        self, make_authenticated_client, audit_db, enterprise_id
    ):
        owner = await make_authenticated_client(UserRole.OWNER)
        await _seed(audit_db, enterprise_id, count=2)
        await _seed(audit_db, OTHER_ENTERPRISE_ID, count=2)

        response = await owner.get("/audit-log")

        foreign = [
            item
            for item in response.json()["items"]
            if item["enterprise_id"] != enterprise_id
        ]
        assert_that(foreign, is_(empty()))

    @pytest.mark.asyncio
    async def test_given_employee_when_reading_then_forbidden(
        self, employee_client, audit_db
    ):
        response = await employee_client.get("/audit-log")

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_admin_role_when_reading_then_forbidden(
        self, make_authenticated_client, audit_db
    ):
        # Owner-level only: ADMIN is an enterprise role, not the audit reader.
        admin = await make_authenticated_client(UserRole.ADMIN)

        response = await admin.get("/audit-log")

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_no_token_when_reading_then_unauthorized(self, test_client):
        response = await test_client.get("/audit-log")

        assert_that(response.status_code, equal_to(401))


class TestAuditLogVerifyEndpoint:
    @pytest.mark.asyncio
    async def test_given_intact_chain_when_verifying_then_reports_valid(
        self, make_authenticated_client, audit_db, enterprise_id
    ):
        owner = await make_authenticated_client(UserRole.OWNER)
        await _seed(audit_db, enterprise_id, count=3)

        response = await owner.get("/audit-log/verify")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["valid"], is_(True))

    @pytest.mark.asyncio
    async def test_given_tampered_chain_when_verifying_then_reports_invalid(
        self, make_authenticated_client, audit_db, enterprise_id
    ):
        owner = await make_authenticated_client(UserRole.OWNER)
        await _seed(audit_db, enterprise_id, count=3)
        await audit_db["audit_log"].update_one(
            {"chain_id": enterprise_id, "seq": 2},
            {"$set": {"resource_id": "doc_rewritten"}},
        )

        response = await owner.get("/audit-log/verify")

        assert_that(response.json()["valid"], is_(False))
        assert_that(response.json()["broken_at_seq"], equal_to(2))
