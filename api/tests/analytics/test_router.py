from datetime import UTC, datetime, timedelta

import pytest
from bson import ObjectId
from hamcrest import assert_that, close_to, equal_to, has_length

from app.api.user.models import UserRole


async def _open_conversation(user_client) -> str:
    create_resp = await user_client.post(
        "/conversations", json={"enterprise_id": user_client.enterprise_id}
    )
    conv_id = create_resp.json()["id"]
    await user_client.post(f"/conversations/{conv_id}/open")
    return conv_id


async def _create_and_close_conversation(user_client, employee_client) -> str:
    conv_id = await _open_conversation(user_client)
    await employee_client.post(f"/conversations/{conv_id}/assign")
    await employee_client.post(f"/conversations/{conv_id}/close")
    return conv_id


class TestAnalyticsSummary:
    @pytest.mark.asyncio
    async def test_given_no_closed_tickets_when_summary_then_returns_zeros(
        self, employee_client
    ):
        response = await employee_client.get("/analytics/summary?days=30")

        assert_that(response.status_code, equal_to(200))
        body = response.json()
        assert_that(body["total_closed"], equal_to(0))
        assert_that(body["avg_per_day"], equal_to(0.0))
        assert_that(body["tickets_by_day"], has_length(0))
        assert_that(body["employees"], has_length(0))

    @pytest.mark.asyncio
    async def test_given_user_role_when_summary_then_returns_403(self, user_client):
        response = await user_client.get("/analytics/summary")

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_unauthenticated_request_when_summary_then_returns_401(
        self, test_client
    ):
        response = await test_client.get("/analytics/summary")

        assert_that(response.status_code, equal_to(401))

    @pytest.mark.asyncio
    async def test_given_closed_tickets_when_summary_then_returns_correct_totals(
        self, user_client, employee_client
    ):
        await _create_and_close_conversation(user_client, employee_client)
        await _create_and_close_conversation(user_client, employee_client)
        await _create_and_close_conversation(user_client, employee_client)

        response = await employee_client.get("/analytics/summary?days=30")

        assert_that(response.status_code, equal_to(200))
        body = response.json()
        assert_that(body["total_closed"], equal_to(3))
        assert_that(body["avg_per_day"], close_to(3 / 30, 0.01))
        assert_that(body["tickets_by_day"], has_length(1))
        assert_that(body["tickets_by_day"][0]["count"], equal_to(3))
        assert_that(body["employees"], has_length(1))
        assert_that(body["employees"][0]["total"], equal_to(3))

    @pytest.mark.asyncio
    async def test_given_closed_ticket_from_other_enterprise_when_summary_then_not_counted(
        self, employee_client, test_db
    ):
        await test_db["conversations"].insert_one(
            {
                "_id": ObjectId(),
                "enterprise_id": "completely-different-enterprise",
                "status": "closed",
                "assigned_employee_id": "some-emp-id",
                "assigned_employee_email": "other@other.com",
                "updated_at": datetime.now(UTC),
                "created_at": datetime.now(UTC),
                "user_id": "some-user",
                "title": "Cross-enterprise ticket",
                "mode": "customer",
            }
        )

        response = await employee_client.get("/analytics/summary?days=30")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["total_closed"], equal_to(0))

    @pytest.mark.asyncio
    async def test_given_closed_ticket_outside_period_when_summary_then_not_counted(
        self, user_client, employee_client, test_db
    ):
        conv_id = await _create_and_close_conversation(user_client, employee_client)
        await test_db["conversations"].update_one(
            {"_id": ObjectId(conv_id)},
            {"$set": {"updated_at": datetime.now(UTC) - timedelta(days=60)}},
        )

        response = await employee_client.get("/analytics/summary?days=30")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["total_closed"], equal_to(0))


class TestAnalyticsEmployeeDetail:
    @pytest.mark.asyncio
    async def test_given_employee_with_no_tickets_when_detail_then_returns_empty(
        self, employee_client
    ):
        employee_id = employee_client.user.id

        response = await employee_client.get(
            f"/analytics/employee/{employee_id}?days=30"
        )

        assert_that(response.status_code, equal_to(200))
        body = response.json()
        assert_that(body["total"], equal_to(0))
        assert_that(body["tickets_by_day"], has_length(0))

    @pytest.mark.asyncio
    async def test_given_tickets_assigned_to_employee_when_detail_then_returns_correct_totals(
        self, user_client, employee_client
    ):
        await _create_and_close_conversation(user_client, employee_client)
        await _create_and_close_conversation(user_client, employee_client)
        employee_id = employee_client.user.id

        response = await employee_client.get(
            f"/analytics/employee/{employee_id}?days=30"
        )

        assert_that(response.status_code, equal_to(200))
        body = response.json()
        assert_that(body["total"], equal_to(2))
        assert_that(body["tickets_by_day"], has_length(1))
        assert_that(body["tickets_by_day"][0]["count"], equal_to(2))

    @pytest.mark.asyncio
    async def test_given_tickets_assigned_to_other_employee_when_detail_then_not_included(
        self, user_client, employee_client, make_authenticated_client
    ):
        other_emp = await make_authenticated_client(
            UserRole.EMPLOYEE, employee_client.enterprise_id
        )
        await _create_and_close_conversation(user_client, other_emp)

        employee_id = employee_client.user.id
        response = await employee_client.get(
            f"/analytics/employee/{employee_id}?days=30"
        )

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["total"], equal_to(0))

    @pytest.mark.asyncio
    async def test_given_unknown_employee_id_when_detail_then_returns_404(
        self, employee_client
    ):
        fake_id = str(ObjectId())

        response = await employee_client.get(f"/analytics/employee/{fake_id}?days=30")

        assert_that(response.status_code, equal_to(404))
