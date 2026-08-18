import pytest
from hamcrest import assert_that, equal_to, has_length, is_

from app.api.security.models import IncidentStatus, SecuritySignal
from app.api.security.repository import SECURITY_INCIDENT_COLLECTION_NAME
from app.api.user.models import UserRole

OTHER_ENTERPRISE_ID = "ent_other_incidents"


async def _seed_incident(test_db, enterprise_id: str, actor_id: str = "actor_1") -> str:
    from datetime import UTC, datetime

    now = datetime.now(UTC)
    result = await test_db[SECURITY_INCIDENT_COLLECTION_NAME].insert_one(
        {
            "signal": str(SecuritySignal.BULK_READ),
            "detected_at": now,
            "event_window_start": now,
            "event_window_end": now,
            "actor_id": actor_id,
            "actor_type": "user",
            "enterprise_id": enterprise_id,
            "threshold": 100,
            "observed_count": 120,
            "status": str(IncidentStatus.OPEN),
            "alert_delivered": True,
        }
    )
    return str(result.inserted_id)


class TestListIncidents:
    @pytest.mark.asyncio
    async def test_given_employee_when_listing_then_forbidden(
        self, make_authenticated_client
    ):
        client = await make_authenticated_client(UserRole.EMPLOYEE)

        response = await client.get("/security-incidents")

        assert_that(response.status_code, is_(equal_to(403)))

    @pytest.mark.asyncio
    async def test_given_owner_when_listing_then_returns_own_tenants_incidents(
        self, make_authenticated_client, test_db
    ):
        owner = await make_authenticated_client(UserRole.OWNER)
        await _seed_incident(test_db, owner.enterprise_id)

        response = await owner.get("/security-incidents")

        assert_that(response.status_code, is_(equal_to(200)))
        assert_that(response.json()["items"], has_length(1))

    @pytest.mark.asyncio
    async def test_given_other_tenants_incident_when_listing_then_excluded(
        self, make_authenticated_client, test_db
    ):
        owner = await make_authenticated_client(UserRole.OWNER)
        await _seed_incident(test_db, OTHER_ENTERPRISE_ID)

        response = await owner.get("/security-incidents")

        # enterprise_id comes from the token, never the request.
        assert_that(response.json()["items"], has_length(0))


class TestIncidentScope:
    @pytest.mark.asyncio
    async def test_given_own_incident_when_scoped_then_returns_counts(
        self, make_authenticated_client, test_db
    ):
        owner = await make_authenticated_client(UserRole.OWNER)
        incident_id = await _seed_incident(test_db, owner.enterprise_id)

        response = await owner.get(f"/security-incidents/{incident_id}/scope")

        assert_that(response.status_code, is_(equal_to(200)))
        body = response.json()
        assert_that(body["incident_id"], is_(equal_to(incident_id)))
        assert_that("affected_user_ids" in body, is_(equal_to(False)))

    @pytest.mark.asyncio
    async def test_given_other_tenants_incident_when_scoped_then_not_found(
        self, make_authenticated_client, test_db
    ):
        owner = await make_authenticated_client(UserRole.OWNER)
        incident_id = await _seed_incident(test_db, OTHER_ENTERPRISE_ID)

        response = await owner.get(f"/security-incidents/{incident_id}/scope")

        # 404 rather than 403 so incident ids cannot be enumerated across tenants.
        assert_that(response.status_code, is_(equal_to(404)))
