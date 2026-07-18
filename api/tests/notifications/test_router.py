import uuid

import pytest
from hamcrest import assert_that, equal_to, greater_than, has_length

from app.api.user.models import UserRole


async def _open_conversation(user_client) -> str:
    """Helper: create a bot conversation and open it (status → open)."""
    create_resp = await user_client.post(
        "/conversations", json={"enterprise_id": user_client.enterprise_id}
    )
    conv_id = create_resp.json()["id"]
    await user_client.post(f"/conversations/{conv_id}/open")
    return conv_id


class TestNotificationList:
    @pytest.mark.asyncio
    async def test_given_employee_with_no_notifications_when_listing_then_returns_empty(
        self, employee_client
    ):
        response = await employee_client.get("/notifications")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["items"], has_length(0))
        assert_that(response.json()["total"], equal_to(0))
        assert_that(response.json()["unread_count"], equal_to(0))

    @pytest.mark.asyncio
    async def test_given_user_role_when_listing_notifications_then_returns_403(
        self, user_client
    ):
        response = await user_client.get("/notifications")

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_unauthenticated_request_when_listing_notifications_then_returns_401(
        self, test_client
    ):
        response = await test_client.get("/notifications")

        assert_that(response.status_code, equal_to(401))


class TestNotificationTriggers:
    @pytest.mark.asyncio
    async def test_given_conversation_opened_when_employee_lists_then_gets_new_ticket_notification(
        self, user_client, employee_client
    ):
        conv_id = await _open_conversation(user_client)

        response = await employee_client.get("/notifications")

        assert_that(response.status_code, equal_to(200))
        items = response.json()["items"]
        assert_that(items, has_length(1))
        assert_that(items[0]["type"], equal_to("new_ticket"))
        assert_that(items[0]["conversation_id"], equal_to(conv_id))
        assert_that(items[0]["is_read"], equal_to(False))

    @pytest.mark.asyncio
    async def test_given_conversation_opened_when_multiple_employees_in_org_then_all_notified(
        self, user_client, employee_client, make_authenticated_client
    ):
        second_employee = await make_authenticated_client(UserRole.EMPLOYEE)

        await _open_conversation(user_client)

        resp1 = await employee_client.get("/notifications")
        resp2 = await second_employee.get("/notifications")

        assert_that(resp1.json()["total"], equal_to(1))
        assert_that(resp2.json()["total"], equal_to(1))

    @pytest.mark.asyncio
    async def test_given_conversation_opened_when_employee_in_different_enterprise_then_not_notified(
        self, user_client, make_authenticated_client
    ):
        # Create an employee in a completely separate enterprise
        other_suffix = uuid.uuid4().hex[:8]
        reg_resp = await user_client.post(
            "/auth/register",
            json={
                "company_name": f"Other Corp {other_suffix}",
                "admin_email": f"owner_{other_suffix}@other.com",
                "admin_password": "SecurePassword123!",
                "privacy_accepted": True,
                "signup_code": "test-signup-code",
            },
        )
        other_enterprise_id = (
            reg_resp.json()["enterprise_id"]
            if "enterprise_id" in reg_resp.json()
            else None
        )

        import jwt

        from app.config import config

        token = reg_resp.json()["access_token"]
        payload = jwt.decode(
            token, config["jwt_secret_key"], algorithms=[config["jwt_algorithm"]]
        )
        other_enterprise_id = payload["enterprise_id"]

        other_employee = await make_authenticated_client(
            UserRole.EMPLOYEE, enterprise_id=other_enterprise_id
        )

        await _open_conversation(user_client)

        response = await other_employee.get("/notifications")

        assert_that(response.json()["total"], equal_to(0))

    @pytest.mark.asyncio
    async def test_given_conversation_assigned_when_employee_lists_then_gets_assigned_notification(
        self, user_client, employee_client
    ):
        conv_id = await _open_conversation(user_client)
        await employee_client.post(f"/conversations/{conv_id}/assign")

        response = await employee_client.get("/notifications")

        types = [n["type"] for n in response.json()["items"]]
        assert "assigned" in types
        assigned = next(n for n in response.json()["items"] if n["type"] == "assigned")
        assert_that(assigned["conversation_id"], equal_to(conv_id))

    @pytest.mark.asyncio
    async def test_given_assigned_conversation_when_user_sends_message_then_employee_gets_new_message_notification(
        self, user_client, employee_client
    ):
        conv_id = await _open_conversation(user_client)
        await employee_client.post(f"/conversations/{conv_id}/assign")

        # Clear existing notifications (new_ticket + assigned) so we can check new_message in isolation
        await employee_client.delete("/notifications")

        await user_client.post(
            f"/conversations/{conv_id}/messages",
            json={"content": "Hello, I need more help please"},
        )

        response = await employee_client.get("/notifications")

        assert_that(response.json()["total"], greater_than(0))
        types = [n["type"] for n in response.json()["items"]]
        assert "new_message" in types
        msg_notif = next(
            n for n in response.json()["items"] if n["type"] == "new_message"
        )
        assert_that(msg_notif["conversation_id"], equal_to(conv_id))

    @pytest.mark.asyncio
    async def test_given_unassigned_open_conversation_when_user_sends_message_then_no_new_message_notification(
        self, user_client, employee_client
    ):
        conv_id = await _open_conversation(user_client)

        # Clear new_ticket notification
        await employee_client.delete("/notifications")

        await user_client.post(
            f"/conversations/{conv_id}/messages",
            json={"content": "Is anyone there?"},
        )

        response = await employee_client.get("/notifications")

        # No new_message notification since conversation is not assigned
        types = [n["type"] for n in response.json()["items"]]
        assert "new_message" not in types


class TestNotificationActions:
    @pytest.mark.asyncio
    async def test_given_unread_notifications_when_marking_all_read_then_unread_count_is_zero(
        self, user_client, employee_client
    ):
        await _open_conversation(user_client)
        before = await employee_client.get("/notifications")
        assert_that(before.json()["unread_count"], greater_than(0))

        mark_resp = await employee_client.post("/notifications/read-all")
        assert_that(mark_resp.status_code, equal_to(204))

        after = await employee_client.get("/notifications")
        assert_that(after.json()["unread_count"], equal_to(0))
        # items still present
        assert_that(after.json()["total"], greater_than(0))

    @pytest.mark.asyncio
    async def test_given_notifications_when_clearing_all_then_list_is_empty(
        self, user_client, employee_client
    ):
        await _open_conversation(user_client)
        before = await employee_client.get("/notifications")
        assert_that(before.json()["total"], greater_than(0))

        clear_resp = await employee_client.delete("/notifications")
        assert_that(clear_resp.status_code, equal_to(204))

        after = await employee_client.get("/notifications")
        assert_that(after.json()["total"], equal_to(0))
        assert_that(after.json()["items"], has_length(0))
        assert_that(after.json()["unread_count"], equal_to(0))

    @pytest.mark.asyncio
    async def test_given_user_role_when_marking_all_read_then_returns_403(
        self, user_client
    ):
        response = await user_client.post("/notifications/read-all")

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_user_role_when_clearing_all_then_returns_403(
        self, user_client
    ):
        response = await user_client.delete("/notifications")

        assert_that(response.status_code, equal_to(403))
