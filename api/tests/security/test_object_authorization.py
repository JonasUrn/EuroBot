"""
Task F2: a role check answers "may this kind of user do this kind of thing",
never "does this particular record belong to them". One test per endpoint that
takes a resource id, asserting tenant A cannot reach tenant B's record.
"""

import uuid

import pytest
from hamcrest import assert_that, equal_to, greater_than, has_length, is_

from app.api.audit.models import AuditAction
from app.api.user.models import UserRole
from tests.audit.steps import audit_records_for

OTHER_ENTERPRISE_ID = "ent_other_tenant"


@pytest.fixture(autouse=True)
def reset_detector():
    from app.api.security.service import detector

    detector._events.clear()
    detector._alerted_at.clear()
    yield
    detector._events.clear()
    detector._alerted_at.clear()


class TestUserEndpoints:
    @pytest.mark.asyncio
    async def test_given_other_tenants_user_when_fetched_then_forbidden(
        self, make_authenticated_client
    ):
        # Was a live cross-tenant read before F2: require_employee passed and no
        # enterprise_id comparison happened at all.
        caller = await make_authenticated_client(UserRole.EMPLOYEE)
        victim = await make_authenticated_client(
            UserRole.EMPLOYEE, enterprise_id=OTHER_ENTERPRISE_ID
        )

        response = await caller.get(f"/users/{victim.user.id}")

        assert_that(response.status_code, is_(equal_to(403)))

    @pytest.mark.asyncio
    async def test_given_own_tenants_user_when_fetched_then_allowed(
        self, make_authenticated_client
    ):
        caller = await make_authenticated_client(UserRole.EMPLOYEE)
        colleague = await make_authenticated_client(UserRole.EMPLOYEE)

        response = await caller.get(f"/users/{colleague.user.id}")

        assert_that(response.status_code, is_(equal_to(200)))

    @pytest.mark.asyncio
    async def test_given_other_tenants_user_when_deleted_then_forbidden(
        self, make_authenticated_client
    ):
        caller = await make_authenticated_client(UserRole.EMPLOYEE)
        victim = await make_authenticated_client(
            UserRole.EMPLOYEE, enterprise_id=OTHER_ENTERPRISE_ID
        )

        response = await caller.delete(f"/users/{victim.user.id}")

        assert_that(response.status_code, is_(equal_to(403)))


class TestEnterpriseEndpoint:
    @pytest.mark.asyncio
    async def test_given_other_tenants_id_when_fetched_then_forbidden(
        self, make_authenticated_client
    ):
        # Used to ignore the path param entirely and serve the caller's own
        # enterprise, so probing ids returned 200 and read as confirmation.
        caller = await make_authenticated_client(UserRole.EMPLOYEE)

        response = await caller.get(f"/enterprises/{OTHER_ENTERPRISE_ID}")

        assert_that(response.status_code, is_(equal_to(403)))

    @pytest.mark.asyncio
    async def test_given_own_id_when_fetched_then_allowed(
        self, make_authenticated_client
    ):
        caller = await make_authenticated_client(UserRole.EMPLOYEE)

        response = await caller.get(f"/enterprises/{caller.enterprise_id}")

        assert_that(response.status_code, is_(equal_to(200)))


class TestAnalyticsEndpoint:
    @pytest.mark.asyncio
    async def test_given_other_tenants_employee_then_not_found_not_forbidden(
        self, make_authenticated_client
    ):
        caller = await make_authenticated_client(UserRole.EMPLOYEE)
        victim = await make_authenticated_client(
            UserRole.EMPLOYEE, enterprise_id=OTHER_ENTERPRISE_ID
        )

        response = await caller.get(f"/analytics/employee/{victim.user.id}")

        # Deliberately 404: a 403 would confirm the id exists, letting a caller
        # enumerate another tenant's employees.
        assert_that(response.status_code, is_(equal_to(404)))


class TestDocumentEndpoints:
    @pytest.mark.asyncio
    async def test_given_unknown_document_when_fetched_then_not_found(
        self, make_authenticated_client
    ):
        caller = await make_authenticated_client(UserRole.EMPLOYEE)

        response = await caller.get(f"/documents/{uuid.uuid4().hex[:24]}")

        assert_that(response.status_code, is_(equal_to(404)))


class TestCrossTenantAuditTrail:
    @pytest.mark.asyncio
    async def test_given_cross_tenant_attempt_then_audit_record_written(
        self, make_authenticated_client, audit_db
    ):
        caller = await make_authenticated_client(UserRole.EMPLOYEE)
        victim = await make_authenticated_client(
            UserRole.EMPLOYEE, enterprise_id=OTHER_ENTERPRISE_ID
        )

        await caller.get(f"/users/{victim.user.id}")

        records = await audit_records_for(
            audit_db, AuditAction.ACCESS_CROSS_TENANT_DENIED
        )
        assert_that(len(records), is_(greater_than(0)))
        # Filed under the caller's tenant, so one actor's probing groups together
        # instead of scattering across the chains of the tenants they probed.
        assert_that(records[0]["enterprise_id"], is_(equal_to(caller.enterprise_id)))
        assert_that(records[0]["status"], is_(equal_to("failure")))

    @pytest.mark.asyncio
    async def test_given_cross_tenant_attempt_then_incident_opens(
        self, make_authenticated_client, test_db
    ):
        from tests.security.steps import incidents_in

        caller = await make_authenticated_client(UserRole.EMPLOYEE)
        victim = await make_authenticated_client(
            UserRole.EMPLOYEE, enterprise_id=OTHER_ENTERPRISE_ID
        )

        await caller.get(f"/users/{victim.user.id}")

        # End to end: F2's refusal feeds E1's detector at a threshold of 1.
        assert_that(await incidents_in(test_db), has_length(1))
