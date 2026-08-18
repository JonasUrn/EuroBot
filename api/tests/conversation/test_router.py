import jwt
import pytest
from hamcrest import assert_that, equal_to, has_key, has_length, none

from app.api.user.models import UserRole
from app.config import config
from tests.conversation.steps import ChatMessageCreateBuilder


class TestConversationRouter:
    @pytest.mark.asyncio
    async def test_given_valid_data_when_creating_conversation_then_returns_201(
        self, user_client
    ):
        response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )

        assert_that(response.status_code, equal_to(201))
        assert_that(response.json(), has_key("id"))
        assert_that(response.json()["status"], equal_to("bot"))

    @pytest.mark.asyncio
    async def test_given_employee_when_creating_internal_conversation_then_has_no_greeting(
        self, employee_client
    ):
        create_response = await employee_client.post(
            "/conversations",
            json={"enterprise_id": employee_client.enterprise_id, "mode": "internal"},
        )
        conversation_id = create_response.json()["id"]

        history_response = await employee_client.get(
            f"/conversations/{conversation_id}/messages"
        )

        assert_that(create_response.status_code, equal_to(201))
        assert_that(create_response.json()["mode"], equal_to("internal"))
        assert_that(history_response.status_code, equal_to(200))
        assert_that(history_response.json()["messages"], has_length(0))
        assert_that(history_response.json()["total"], equal_to(0))

    @pytest.mark.asyncio
    async def test_given_customer_when_creating_internal_conversation_then_returns_403(
        self, user_client
    ):
        response = await user_client.post(
            "/conversations",
            json={"enterprise_id": user_client.enterprise_id, "mode": "internal"},
        )

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_existing_conversation_when_get_by_id_then_returns_conversation(
        self, user_client
    ):
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]

        response = await user_client.get(f"/conversations/{conversation_id}")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["id"], equal_to(conversation_id))

    @pytest.mark.asyncio
    async def test_given_nonexistent_conversation_when_get_by_id_then_returns_404(
        self, user_client
    ):
        response = await user_client.get("/conversations/507f1f77bcf86cd799439011")

        assert_that(response.status_code, equal_to(404))
        assert_that(response.json()["detail"], equal_to("Conversation not found"))

    @pytest.mark.asyncio
    async def test_given_conversations_when_listing_then_returns_paginated_list(
        self, user_client
    ):
        await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )

        response = await user_client.get("/conversations")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["conversations"], has_length(2))
        assert_that(response.json()["total"], equal_to(2))

    @pytest.mark.asyncio
    async def test_given_title_update_when_patching_then_updates_conversation(
        self, user_client
    ):
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]

        response = await user_client.patch(
            f"/conversations/{conversation_id}",
            json={"title": "New Title"},
        )

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["title"], equal_to("New Title"))

    @pytest.mark.asyncio
    async def test_given_existing_conversation_when_deleting_then_returns_204(
        self, user_client
    ):
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]

        response = await user_client.delete(f"/conversations/{conversation_id}")

        assert_that(response.status_code, equal_to(204))

    @pytest.mark.asyncio
    async def test_given_nonexistent_conversation_when_deleting_then_returns_404(
        self, user_client
    ):
        response = await user_client.delete("/conversations/507f1f77bcf86cd799439011")

        assert_that(response.status_code, equal_to(404))


class TestOrgConversationsRouter:
    async def _register_owner(
        self, test_client, company: str, email: str
    ) -> tuple[str, str, str]:
        response = await test_client.post(
            "/auth/register",
            json={
                "company_name": company,
                "admin_email": email,
                "admin_password": "SecurePassword123!",
                "privacy_accepted": True,
                "signup_code": "test-signup-code",
            },
        )
        token = response.json()["access_token"]
        payload = jwt.decode(
            token, config["jwt_secret_key"], algorithms=[config["jwt_algorithm"]]
        )
        return token, payload["sub"], payload["enterprise_id"]

    @pytest.mark.asyncio
    async def test_given_employee_token_when_listing_org_conversations_then_returns_200(
        self, test_client
    ):
        owner_token, _, enterprise_id = await self._register_owner(
            test_client, "Org List Corp", "orglist@test.com"
        )
        customer_response = await test_client.post(
            f"/auth/register/customer?enterprise_id={enterprise_id}",
            json={
                "email": "orglist-customer@test.com",
                "password": "SecurePassword123!",
                "privacy_accepted": True,
            },
        )
        customer_token = customer_response.json()["access_token"]

        await test_client.post(
            "/conversations",
            headers={"Authorization": f"Bearer {customer_token}"},
            json={"enterprise_id": enterprise_id},
        )
        await test_client.post(
            "/conversations",
            headers={"Authorization": f"Bearer {customer_token}"},
            json={"enterprise_id": enterprise_id},
        )

        response = await test_client.get(
            "/conversations/organization",
            headers={"Authorization": f"Bearer {owner_token}"},
        )

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["conversations"], has_length(2))
        assert_that(response.json()["total"], equal_to(2))

    @pytest.mark.asyncio
    async def test_given_employee_token_when_listing_org_conversations_then_includes_creator_email(
        self, test_client
    ):
        owner_token, _, enterprise_id = await self._register_owner(
            test_client, "Creator Email Corp", "creatoremail@test.com"
        )
        customer_response = await test_client.post(
            f"/auth/register/customer?enterprise_id={enterprise_id}",
            json={
                "email": "creator-customer@test.com",
                "password": "SecurePassword123!",
                "privacy_accepted": True,
            },
        )
        customer_token = customer_response.json()["access_token"]

        await test_client.post(
            "/conversations",
            headers={"Authorization": f"Bearer {customer_token}"},
            json={"enterprise_id": enterprise_id},
        )

        response = await test_client.get(
            "/conversations/organization",
            headers={"Authorization": f"Bearer {owner_token}"},
        )

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["conversations"][0], has_key("creator_email"))

    @pytest.mark.asyncio
    async def test_given_customer_conversation_when_employee_lists_org_then_includes_it(
        self, test_client
    ):
        owner_response = await test_client.post(
            "/auth/register",
            json={
                "company_name": "Customer Visibility Corp",
                "admin_email": "owner@visibilitycorp.com",
                "admin_password": "SecurePassword123!",
                "privacy_accepted": True,
                "signup_code": "test-signup-code",
            },
        )
        owner_token = owner_response.json()["access_token"]
        owner_payload = jwt.decode(
            owner_token,
            config["jwt_secret_key"],
            algorithms=[config["jwt_algorithm"]],
        )

        customer_response = await test_client.post(
            f"/auth/register/customer?enterprise_id={owner_payload['enterprise_id']}",
            json={
                "email": "customer@visibilitycorp.com",
                "password": "SecurePassword123!",
                "privacy_accepted": True,
            },
        )
        customer_token = customer_response.json()["access_token"]

        create_response = await test_client.post(
            "/conversations",
            headers={"Authorization": f"Bearer {customer_token}"},
            json={"enterprise_id": owner_payload["enterprise_id"]},
        )
        customer_conversation_id = create_response.json()["id"]

        response = await test_client.get(
            "/conversations/organization",
            headers={"Authorization": f"Bearer {owner_token}"},
        )

        assert_that(response.status_code, equal_to(200))
        conversation_ids = [item["id"] for item in response.json()["conversations"]]
        assert_that(customer_conversation_id in conversation_ids, equal_to(True))

    @pytest.mark.asyncio
    async def test_given_no_token_when_listing_org_conversations_then_returns_403(
        self, test_client
    ):
        response = await test_client.get("/conversations/organization")

        assert_that(response.status_code, equal_to(401))

    @pytest.mark.asyncio
    async def test_given_user_role_token_when_listing_org_conversations_then_returns_403(
        self, test_client
    ):
        owner_response = await test_client.post(
            "/auth/register",
            json={
                "company_name": "User Role Corp",
                "admin_email": "owner@userrolecorp.com",
                "admin_password": "SecurePassword123!",
                "privacy_accepted": True,
                "signup_code": "test-signup-code",
            },
        )
        owner_payload = jwt.decode(
            owner_response.json()["access_token"],
            config["jwt_secret_key"],
            algorithms=[config["jwt_algorithm"]],
        )
        enterprise_id = owner_payload["enterprise_id"]

        customer_response = await test_client.post(
            f"/auth/register/customer?enterprise_id={enterprise_id}",
            json={
                "email": "customer@userrolecorp.com",
                "password": "SecurePassword123!",
                "privacy_accepted": True,
            },
        )
        customer_token = customer_response.json()["access_token"]

        response = await test_client.get(
            "/conversations/organization",
            headers={"Authorization": f"Bearer {customer_token}"},
        )

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_employee_token_when_listing_org_conversations_with_status_then_filters_results(
        self, test_client
    ):
        owner_token, _, enterprise_id = await self._register_owner(
            test_client, "Org Filter Corp", "orgfilter@test.com"
        )
        customer_response = await test_client.post(
            f"/auth/register/customer?enterprise_id={enterprise_id}",
            json={
                "email": "filter-customer@test.com",
                "password": "SecurePassword123!",
                "privacy_accepted": True,
            },
        )
        customer_token = customer_response.json()["access_token"]

        conversation_response = await test_client.post(
            "/conversations",
            headers={"Authorization": f"Bearer {customer_token}"},
            json={"enterprise_id": enterprise_id},
        )
        conversation_id = conversation_response.json()["id"]

        # Open conversation (BOT -> OPEN), then owner assigns (OPEN -> EMPLOYEE)
        await test_client.post(
            f"/conversations/{conversation_id}/open",
            headers={"Authorization": f"Bearer {customer_token}"},
        )
        await test_client.post(
            f"/conversations/{conversation_id}/assign",
            headers={"Authorization": f"Bearer {owner_token}"},
        )

        open_response = await test_client.get(
            "/conversations/organization?status=open",
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        employee_response = await test_client.get(
            "/conversations/organization?status=employee",
            headers={"Authorization": f"Bearer {owner_token}"},
        )

        assert_that(open_response.status_code, equal_to(200))
        assert_that(open_response.json()["conversations"], has_length(0))
        assert_that(employee_response.status_code, equal_to(200))
        assert_that(employee_response.json()["conversations"], has_length(1))

    @pytest.mark.asyncio
    async def test_given_employee_token_when_listing_conversation_states_then_returns_all_states(
        self, test_client
    ):
        token, _, _ = await self._register_owner(
            test_client, "States Corp", "states@test.com"
        )

        response = await test_client.get(
            "/conversations/states",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json(), equal_to(["bot", "open", "employee", "closed"]))


class TestChatMessageRouter:
    @pytest.mark.asyncio
    async def test_given_conversation_when_get_messages_then_returns_greeting_message(
        self, user_client
    ):
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]

        response = await user_client.get(f"/conversations/{conversation_id}/messages")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["messages"], has_length(1))
        assert_that(response.json()["total"], equal_to(1))

    @pytest.mark.asyncio
    async def test_given_customer_conversation_when_owner_gets_messages_then_returns_200(
        self, test_client
    ):
        owner_response = await test_client.post(
            "/auth/register",
            json={
                "company_name": "History Access Corp",
                "admin_email": "owner@historyaccesscorp.com",
                "admin_password": "SecurePassword123!",
                "privacy_accepted": True,
                "signup_code": "test-signup-code",
            },
        )
        owner_token = owner_response.json()["access_token"]
        owner_payload = jwt.decode(
            owner_token,
            config["jwt_secret_key"],
            algorithms=[config["jwt_algorithm"]],
        )

        customer_response = await test_client.post(
            f"/auth/register/customer?enterprise_id={owner_payload['enterprise_id']}",
            json={
                "email": "customer@historyaccesscorp.com",
                "password": "SecurePassword123!",
                "privacy_accepted": True,
            },
        )
        customer_token = customer_response.json()["access_token"]

        create_response = await test_client.post(
            "/conversations",
            headers={"Authorization": f"Bearer {customer_token}"},
            json={"enterprise_id": owner_payload["enterprise_id"]},
        )
        conversation_id = create_response.json()["id"]

        response = await test_client.get(
            f"/conversations/{conversation_id}/messages",
            headers={"Authorization": f"Bearer {owner_token}"},
        )

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["messages"], has_length(1))

    @pytest.mark.asyncio
    async def test_given_employee_message_when_posting_then_returns_201(
        self, user_client, employee_client
    ):
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]

        # Open then assign so employee is the assigned employee
        await user_client.post(f"/conversations/{conversation_id}/open")
        await employee_client.post(f"/conversations/{conversation_id}/assign")

        message_data = ChatMessageCreateBuilder().with_content("Employee help").build()

        response = await employee_client.post(
            f"/conversations/{conversation_id}/messages/employee", json=message_data
        )

        assert_that(response.status_code, equal_to(201))
        assert_that(response.json()["role"], equal_to("employee"))
        assert_that(response.json()["content"], equal_to("Employee help"))

    @pytest.mark.asyncio
    async def test_given_nonexistent_conversation_when_posting_employee_message_then_returns_404(
        self, employee_client
    ):
        message_data = ChatMessageCreateBuilder().build()

        response = await employee_client.post(
            "/conversations/507f1f77bcf86cd799439011/messages/employee",
            json=message_data,
        )

        assert_that(response.status_code, equal_to(404))


class TestConversationLanguage:
    """`PATCH /conversations/{id}/language` -- the visitor's picker.

    The value is stored on the conversation rather than in the browser so the
    choice survives a reload, means "from this point on" without extra
    plumbing, and reaches the assigned employee through the object the inbox
    already renders.
    """

    @pytest.mark.asyncio
    async def test_given_new_conversation_then_language_seeded_from_org_default(
        self, user_client, test_db
    ):
        await test_db["enterprise_settings"].update_one(
            {"enterprise_id": user_client.enterprise_id},
            {"$set": {"default_language": "lt", "enabled_languages": ["en", "lt"]}},
        )

        response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )

        assert_that(response.status_code, equal_to(201))
        assert_that(response.json()["language"], equal_to("lt"))

    @pytest.mark.asyncio
    async def test_given_enabled_language_when_patching_then_returns_200_with_language(
        self, user_client, test_db
    ):
        await test_db["enterprise_settings"].update_one(
            {"enterprise_id": user_client.enterprise_id},
            {"$set": {"default_language": "en", "enabled_languages": ["en", "lt"]}},
        )
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]

        response = await user_client.patch(
            f"/conversations/{conversation_id}/language", json={"language": "lt"}
        )

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["language"], equal_to("lt"))

    @pytest.mark.asyncio
    async def test_given_legacy_language_value_when_patching_then_normalized(
        self, user_client, test_db
    ):
        await test_db["enterprise_settings"].update_one(
            {"enterprise_id": user_client.enterprise_id},
            {"$set": {"default_language": "en", "enabled_languages": ["en", "lt"]}},
        )
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]

        response = await user_client.patch(
            f"/conversations/{conversation_id}/language",
            json={"language": "lithuanian"},
        )

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["language"], equal_to("lt"))

    @pytest.mark.asyncio
    async def test_given_language_not_enabled_for_org_when_patching_then_returns_400(
        self, user_client, test_db
    ):
        """Registry membership is not enough. A visitor must not be able to
        select a language the organisation has not turned on -- in AI-only mode
        that is also the language with no fallback message written for it."""
        await test_db["enterprise_settings"].update_one(
            {"enterprise_id": user_client.enterprise_id},
            {"$set": {"default_language": "en", "enabled_languages": ["en"]}},
        )
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]

        response = await user_client.patch(
            f"/conversations/{conversation_id}/language", json={"language": "lt"}
        )

        assert_that(response.status_code, equal_to(400))

    @pytest.mark.asyncio
    async def test_given_unregistered_language_when_patching_then_returns_422(
        self, user_client
    ):
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]

        response = await user_client.patch(
            f"/conversations/{conversation_id}/language", json={"language": "pl"}
        )

        assert_that(response.status_code, equal_to(422))

    @pytest.mark.asyncio
    async def test_given_other_users_conversation_when_patching_then_returns_403(
        self, user_client, make_authenticated_client
    ):
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]
        other_user = await make_authenticated_client(UserRole.USER)

        response = await other_user.patch(
            f"/conversations/{conversation_id}/language", json={"language": "en"}
        )

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_nonexistent_conversation_when_patching_then_returns_404(
        self, user_client
    ):
        response = await user_client.patch(
            "/conversations/507f1f77bcf86cd799439011/language",
            json={"language": "en"},
        )

        assert_that(response.status_code, equal_to(404))

    @pytest.mark.asyncio
    async def test_given_employee_listing_org_conversations_then_sees_language(
        self, user_client, employee_client, test_db
    ):
        """The employee gets the visitor's choice with no extra call, which is
        the whole reason the field lives on the conversation."""
        await test_db["enterprise_settings"].update_one(
            {"enterprise_id": user_client.enterprise_id},
            {"$set": {"default_language": "en", "enabled_languages": ["en", "lt"]}},
        )
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]
        await user_client.patch(
            f"/conversations/{conversation_id}/language", json={"language": "lt"}
        )
        await user_client.post(f"/conversations/{conversation_id}/open")

        response = await employee_client.get(
            "/conversations/organization",
            params={"scope": "mine_or_unassigned"},
        )

        assert_that(response.status_code, equal_to(200))
        row = next(
            c for c in response.json()["conversations"] if c["id"] == conversation_id
        )
        assert_that(row["language"], equal_to("lt"))


class TestConversationOpen:
    @pytest.mark.asyncio
    async def test_given_bot_conversation_when_user_opens_then_returns_200(
        self, user_client
    ):
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]

        response = await user_client.post(f"/conversations/{conversation_id}/open")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["status"], equal_to("open"))

    @pytest.mark.asyncio
    async def test_given_already_open_conversation_when_opening_then_returns_200(
        self, user_client
    ):
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]
        await user_client.post(f"/conversations/{conversation_id}/open")

        response = await user_client.post(f"/conversations/{conversation_id}/open")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["status"], equal_to("open"))

    @pytest.mark.asyncio
    async def test_given_nonexistent_conversation_when_opening_then_returns_404(
        self, user_client
    ):
        response = await user_client.post(
            "/conversations/507f1f77bcf86cd799439011/open"
        )

        assert_that(response.status_code, equal_to(404))

    @pytest.mark.asyncio
    async def test_given_other_users_conversation_when_opening_then_returns_403(
        self, user_client, make_authenticated_client
    ):
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]

        other_user = await make_authenticated_client(UserRole.USER)

        response = await other_user.post(f"/conversations/{conversation_id}/open")

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_employee_when_opening_conversation_then_returns_403(
        self, user_client, employee_client
    ):
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]

        response = await employee_client.post(f"/conversations/{conversation_id}/open")

        assert_that(response.status_code, equal_to(403))


class TestConversationAssign:
    async def _create_open_conversation(self, user_client) -> str:
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]
        await user_client.post(f"/conversations/{conversation_id}/open")
        return conversation_id

    @pytest.mark.asyncio
    async def test_given_open_conversation_when_employee_assigns_then_returns_200(
        self, user_client, employee_client
    ):
        conversation_id = await self._create_open_conversation(user_client)

        response = await employee_client.post(
            f"/conversations/{conversation_id}/assign"
        )

        assert_that(response.status_code, equal_to(200))
        assert_that(
            response.json()["assigned_employee_id"], equal_to(employee_client.user.id)
        )

    @pytest.mark.asyncio
    async def test_given_already_assigned_conversation_when_assigning_then_returns_409(
        self, user_client, employee_client, make_authenticated_client
    ):
        conversation_id = await self._create_open_conversation(user_client)
        await employee_client.post(f"/conversations/{conversation_id}/assign")

        second_employee = await make_authenticated_client(UserRole.EMPLOYEE)
        response = await second_employee.post(
            f"/conversations/{conversation_id}/assign"
        )

        assert_that(response.status_code, equal_to(409))

    @pytest.mark.asyncio
    async def test_given_closed_conversation_when_assigning_then_returns_409(
        self, user_client, employee_client
    ):
        conversation_id = await self._create_open_conversation(user_client)
        await employee_client.post(f"/conversations/{conversation_id}/assign")
        await employee_client.post(f"/conversations/{conversation_id}/close")

        response = await employee_client.post(
            f"/conversations/{conversation_id}/assign"
        )

        assert_that(response.status_code, equal_to(409))

    @pytest.mark.asyncio
    async def test_given_different_enterprise_employee_when_assigning_then_returns_403(
        self, user_client, make_authenticated_client
    ):
        conversation_id = await self._create_open_conversation(user_client)

        foreign_employee = await make_authenticated_client(
            UserRole.EMPLOYEE, enterprise_id="foreign_enterprise"
        )
        response = await foreign_employee.post(
            f"/conversations/{conversation_id}/assign"
        )

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_user_role_when_assigning_then_returns_403(
        self, user_client, make_authenticated_client
    ):
        conversation_id = await self._create_open_conversation(user_client)

        second_user = await make_authenticated_client(UserRole.USER)
        response = await second_user.post(f"/conversations/{conversation_id}/assign")

        assert_that(response.status_code, equal_to(403))


class TestConversationAssignTo:
    async def _create_open_conversation(self, user_client) -> str:
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]
        await user_client.post(f"/conversations/{conversation_id}/open")
        return conversation_id

    @pytest.mark.asyncio
    async def test_given_open_conversation_when_admin_assigns_to_employee_then_returns_200(
        self, user_client, employee_client, make_authenticated_client
    ):
        conversation_id = await self._create_open_conversation(user_client)
        admin_client = await make_authenticated_client(UserRole.ADMIN)

        response = await admin_client.post(
            f"/conversations/{conversation_id}/assign-to",
            json={"employee_id": employee_client.user.id},
        )

        assert_that(response.status_code, equal_to(200))
        assert_that(
            response.json()["assigned_employee_id"], equal_to(employee_client.user.id)
        )
        assert_that(response.json()["status"], equal_to("employee"))

    @pytest.mark.asyncio
    async def test_given_open_conversation_when_owner_assigns_to_employee_then_returns_200(
        self, user_client, employee_client, make_authenticated_client
    ):
        conversation_id = await self._create_open_conversation(user_client)
        owner_client = await make_authenticated_client(UserRole.OWNER)

        response = await owner_client.post(
            f"/conversations/{conversation_id}/assign-to",
            json={"employee_id": employee_client.user.id},
        )

        assert_that(response.status_code, equal_to(200))
        assert_that(
            response.json()["assigned_employee_id"], equal_to(employee_client.user.id)
        )

    @pytest.mark.asyncio
    async def test_given_employee_role_when_using_assign_to_then_returns_403(
        self, user_client, employee_client, make_authenticated_client
    ):
        conversation_id = await self._create_open_conversation(user_client)
        target_employee = await make_authenticated_client(UserRole.EMPLOYEE)

        response = await employee_client.post(
            f"/conversations/{conversation_id}/assign-to",
            json={"employee_id": target_employee.user.id},
        )

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_user_role_when_using_assign_to_then_returns_403(
        self, user_client, make_authenticated_client
    ):
        conversation_id = await self._create_open_conversation(user_client)
        employee = await make_authenticated_client(UserRole.EMPLOYEE)
        second_user = await make_authenticated_client(UserRole.USER)

        response = await second_user.post(
            f"/conversations/{conversation_id}/assign-to",
            json={"employee_id": employee.user.id},
        )

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_nonexistent_employee_when_admin_assigns_then_returns_404(
        self, user_client, make_authenticated_client
    ):
        conversation_id = await self._create_open_conversation(user_client)
        admin_client = await make_authenticated_client(UserRole.ADMIN)

        response = await admin_client.post(
            f"/conversations/{conversation_id}/assign-to",
            json={"employee_id": "000000000000000000000000"},
        )

        assert_that(response.status_code, equal_to(404))

    @pytest.mark.asyncio
    async def test_given_different_enterprise_employee_when_admin_assigns_then_returns_403(
        self, user_client, make_authenticated_client
    ):
        conversation_id = await self._create_open_conversation(user_client)
        admin_client = await make_authenticated_client(UserRole.ADMIN)
        foreign_employee = await make_authenticated_client(
            UserRole.EMPLOYEE, enterprise_id="foreign_enterprise"
        )

        response = await admin_client.post(
            f"/conversations/{conversation_id}/assign-to",
            json={"employee_id": foreign_employee.user.id},
        )

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_customer_user_as_target_when_admin_assigns_then_returns_400(
        self, user_client, make_authenticated_client
    ):
        conversation_id = await self._create_open_conversation(user_client)
        admin_client = await make_authenticated_client(UserRole.ADMIN)
        customer = await make_authenticated_client(UserRole.USER)

        response = await admin_client.post(
            f"/conversations/{conversation_id}/assign-to",
            json={"employee_id": customer.user.id},
        )

        assert_that(response.status_code, equal_to(400))

    @pytest.mark.asyncio
    async def test_given_already_assigned_conversation_when_admin_uses_assign_to_then_returns_409(
        self, user_client, employee_client, make_authenticated_client
    ):
        conversation_id = await self._create_open_conversation(user_client)
        await employee_client.post(f"/conversations/{conversation_id}/assign")
        admin_client = await make_authenticated_client(UserRole.ADMIN)
        second_employee = await make_authenticated_client(UserRole.EMPLOYEE)

        response = await admin_client.post(
            f"/conversations/{conversation_id}/assign-to",
            json={"employee_id": second_employee.user.id},
        )

        assert_that(response.status_code, equal_to(409))

    @pytest.mark.asyncio
    async def test_given_closed_conversation_when_admin_assigns_then_returns_409(
        self, user_client, employee_client, make_authenticated_client
    ):
        conversation_id = await self._create_open_conversation(user_client)
        await employee_client.post(f"/conversations/{conversation_id}/assign")
        await employee_client.post(f"/conversations/{conversation_id}/close")
        admin_client = await make_authenticated_client(UserRole.ADMIN)
        second_employee = await make_authenticated_client(UserRole.EMPLOYEE)

        response = await admin_client.post(
            f"/conversations/{conversation_id}/assign-to",
            json={"employee_id": second_employee.user.id},
        )

        assert_that(response.status_code, equal_to(409))


class TestConversationUnassign:
    async def _create_assigned_conversation(self, user_client, employee_client) -> str:
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]
        await user_client.post(f"/conversations/{conversation_id}/open")
        await employee_client.post(f"/conversations/{conversation_id}/assign")
        return conversation_id

    @pytest.mark.asyncio
    async def test_given_assigned_conversation_when_employee_unassigns_then_returns_200(
        self, user_client, employee_client
    ):
        conversation_id = await self._create_assigned_conversation(
            user_client, employee_client
        )

        response = await employee_client.post(
            f"/conversations/{conversation_id}/unassign"
        )

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["assigned_employee_id"], none())

    @pytest.mark.asyncio
    async def test_given_assigned_conversation_when_different_employee_unassigns_then_returns_403(
        self, user_client, employee_client, make_authenticated_client
    ):
        conversation_id = await self._create_assigned_conversation(
            user_client, employee_client
        )

        other_employee = await make_authenticated_client(UserRole.EMPLOYEE)
        response = await other_employee.post(
            f"/conversations/{conversation_id}/unassign"
        )

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_closed_conversation_when_unassigning_then_returns_409(
        self, user_client, employee_client
    ):
        conversation_id = await self._create_assigned_conversation(
            user_client, employee_client
        )
        await employee_client.post(f"/conversations/{conversation_id}/close")

        response = await employee_client.post(
            f"/conversations/{conversation_id}/unassign"
        )

        assert_that(response.status_code, equal_to(409))


class TestConversationClose:
    async def _create_assigned_conversation(self, user_client, employee_client) -> str:
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]
        await user_client.post(f"/conversations/{conversation_id}/open")
        await employee_client.post(f"/conversations/{conversation_id}/assign")
        return conversation_id

    @pytest.mark.asyncio
    async def test_given_assigned_conversation_when_employee_closes_then_returns_200(
        self, user_client, employee_client
    ):
        conversation_id = await self._create_assigned_conversation(
            user_client, employee_client
        )

        response = await employee_client.post(f"/conversations/{conversation_id}/close")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["status"], equal_to("closed"))

    @pytest.mark.asyncio
    async def test_given_assigned_conversation_when_different_employee_closes_then_returns_403(
        self, user_client, employee_client, make_authenticated_client
    ):
        conversation_id = await self._create_assigned_conversation(
            user_client, employee_client
        )

        other_employee = await make_authenticated_client(UserRole.EMPLOYEE)
        response = await other_employee.post(f"/conversations/{conversation_id}/close")

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_already_closed_conversation_when_closing_again_then_returns_200(
        self, user_client, employee_client
    ):
        conversation_id = await self._create_assigned_conversation(
            user_client, employee_client
        )
        await employee_client.post(f"/conversations/{conversation_id}/close")

        response = await employee_client.post(f"/conversations/{conversation_id}/close")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["status"], equal_to("closed"))


class TestEmployeeMessagePermissions:
    @pytest.mark.asyncio
    async def test_given_non_assigned_employee_when_sending_message_then_returns_403(
        self, user_client, employee_client
    ):
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]
        await user_client.post(f"/conversations/{conversation_id}/open")
        message_data = ChatMessageCreateBuilder().with_content("Hello").build()

        response = await employee_client.post(
            f"/conversations/{conversation_id}/messages/employee", json=message_data
        )

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_assigned_employee_when_sending_message_then_returns_201(
        self, user_client, employee_client
    ):
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]
        await user_client.post(f"/conversations/{conversation_id}/open")
        await employee_client.post(f"/conversations/{conversation_id}/assign")
        message_data = ChatMessageCreateBuilder().with_content("Hello").build()

        response = await employee_client.post(
            f"/conversations/{conversation_id}/messages/employee", json=message_data
        )

        assert_that(response.status_code, equal_to(201))

    @pytest.mark.asyncio
    async def test_given_closed_conversation_when_employee_sends_message_then_returns_403(
        self, user_client, employee_client
    ):
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]
        await user_client.post(f"/conversations/{conversation_id}/open")
        await employee_client.post(f"/conversations/{conversation_id}/assign")
        await employee_client.post(f"/conversations/{conversation_id}/close")
        message_data = ChatMessageCreateBuilder().with_content("Hello").build()

        response = await employee_client.post(
            f"/conversations/{conversation_id}/messages/employee", json=message_data
        )

        assert_that(response.status_code, equal_to(403))


class TestAnonymousConversationRouter:
    @pytest.mark.asyncio
    async def test_given_anonymous_user_when_creating_conversation_then_returns_201(
        self, anonymous_client
    ):
        response = await anonymous_client.post(
            "/conversations", json={"enterprise_id": anonymous_client.enterprise_id}
        )

        assert_that(response.status_code, equal_to(201))
        assert_that(response.json(), has_key("id"))
        assert_that(response.json()["status"], equal_to("bot"))

    @pytest.mark.asyncio
    async def test_given_anonymous_user_when_creating_conversation_then_enterprise_from_jwt(
        self, anonymous_client
    ):
        response = await anonymous_client.post(
            "/conversations", json={"enterprise_id": "some_other_id"}
        )

        assert_that(response.status_code, equal_to(201))
        assert_that(
            response.json()["enterprise_id"], equal_to(anonymous_client.enterprise_id)
        )

    @pytest.mark.asyncio
    async def test_given_anonymous_user_when_getting_own_conversation_then_returns_200(
        self, anonymous_client
    ):
        create_response = await anonymous_client.post(
            "/conversations", json={"enterprise_id": anonymous_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]

        response = await anonymous_client.get(f"/conversations/{conversation_id}")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["id"], equal_to(conversation_id))

    @pytest.mark.asyncio
    async def test_given_anonymous_user_when_accessing_other_users_conversation_then_returns_403(
        self, anonymous_client, user_client
    ):
        create_response = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create_response.json()["id"]

        response = await anonymous_client.get(f"/conversations/{conversation_id}")

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_anonymous_user_when_listing_conversations_then_returns_only_own(
        self, anonymous_client
    ):
        await anonymous_client.post(
            "/conversations", json={"enterprise_id": anonymous_client.enterprise_id}
        )
        await anonymous_client.post(
            "/conversations", json={"enterprise_id": anonymous_client.enterprise_id}
        )

        response = await anonymous_client.get("/conversations")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["total"], equal_to(2))

    @pytest.mark.asyncio
    async def test_given_anonymous_user_when_accessing_org_conversations_then_returns_403(
        self, anonymous_client
    ):
        response = await anonymous_client.get("/conversations/organization")

        assert_that(response.status_code, equal_to(403))


class TestAssignmentHardening:
    """Epic 04 Part C. Four gaps, all verified in the code rather than
    hypothesised."""

    @staticmethod
    async def _escalated(user_client) -> str:
        create = await user_client.post(
            "/conversations", json={"enterprise_id": user_client.enterprise_id}
        )
        conversation_id = create.json()["id"]
        await user_client.post(f"/conversations/{conversation_id}/open")
        return conversation_id

    # --- C1: admins could not reply at all ---

    @pytest.mark.asyncio
    async def test_given_unassigned_conversation_when_admin_replies_then_200(
        self, user_client, make_authenticated_client
    ):
        conversation_id = await self._escalated(user_client)
        admin = await make_authenticated_client(
            UserRole.ADMIN, enterprise_id=user_client.enterprise_id
        )

        response = await admin.post(
            f"/conversations/{conversation_id}/messages/employee",
            json={"content": "Stepping in here."},
        )

        assert_that(response.status_code, equal_to(201))

    @pytest.mark.asyncio
    async def test_given_admin_reply_then_assignment_is_left_untouched(
        self, user_client, employee_client, make_authenticated_client
    ):
        """D15. An admin stepping in does not claim the ticket and does not
        steal it from the assigned employee."""
        conversation_id = await self._escalated(user_client)
        await employee_client.post(f"/conversations/{conversation_id}/assign")
        admin = await make_authenticated_client(
            UserRole.ADMIN, enterprise_id=user_client.enterprise_id
        )

        response = await admin.post(
            f"/conversations/{conversation_id}/messages/employee",
            json={"content": "Adding context."},
        )

        assert_that(response.status_code, equal_to(201))
        after = await admin.get(f"/conversations/{conversation_id}")
        assert_that(
            after.json()["assigned_employee_id"], equal_to(employee_client.user.id)
        )

    @pytest.mark.asyncio
    async def test_given_other_enterprise_when_admin_replies_then_403(
        self, user_client, make_authenticated_client
    ):
        conversation_id = await self._escalated(user_client)
        # An explicit foreign enterprise: `make_authenticated_client` defaults
        # to the shared test enterprise, which would not be cross-tenant at all.
        outsider = await make_authenticated_client(
            UserRole.ADMIN, enterprise_id="ent_someone_else"
        )

        response = await outsider.post(
            f"/conversations/{conversation_id}/messages/employee",
            json={"content": "Not mine."},
        )

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_unassigned_conversation_when_employee_replies_then_403(
        self, user_client, employee_client
    ):
        """The employee rule is unchanged."""
        conversation_id = await self._escalated(user_client)

        response = await employee_client.post(
            f"/conversations/{conversation_id}/messages/employee",
            json={"content": "Not mine to answer."},
        )

        assert_that(response.status_code, equal_to(403))

    # --- C2: reassign ---

    @pytest.mark.asyncio
    async def test_given_assigned_conversation_when_admin_reassigns_then_200(
        self, user_client, employee_client, make_authenticated_client
    ):
        conversation_id = await self._escalated(user_client)
        await employee_client.post(f"/conversations/{conversation_id}/assign")
        admin = await make_authenticated_client(
            UserRole.ADMIN, enterprise_id=user_client.enterprise_id
        )
        other = await make_authenticated_client(
            UserRole.EMPLOYEE, enterprise_id=user_client.enterprise_id
        )

        response = await admin.post(
            f"/conversations/{conversation_id}/reassign",
            json={"employee_id": other.user.id},
        )

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["assigned_employee_id"], equal_to(other.user.id))

    @pytest.mark.asyncio
    async def test_given_reassign_then_no_specialist_unavailable_message_is_sent(
        self, user_client, employee_client, make_authenticated_client
    ):
        """`unassign` injects a visitor-facing "this specialist is no longer
        available" message. A reassign must not: the ticket goes straight to
        another agent, so telling the customer otherwise would be false."""
        conversation_id = await self._escalated(user_client)
        await employee_client.post(f"/conversations/{conversation_id}/assign")
        admin = await make_authenticated_client(
            UserRole.ADMIN, enterprise_id=user_client.enterprise_id
        )
        other = await make_authenticated_client(
            UserRole.EMPLOYEE, enterprise_id=user_client.enterprise_id
        )

        await admin.post(
            f"/conversations/{conversation_id}/reassign",
            json={"employee_id": other.user.id},
        )

        history = await admin.get(f"/conversations/{conversation_id}/messages")
        contents = " ".join(m["content"] for m in history.json()["messages"])
        assert_that("no longer available" in contents, equal_to(False))

    @pytest.mark.asyncio
    async def test_given_employee_when_reassigning_then_403(
        self, user_client, employee_client, make_authenticated_client
    ):
        conversation_id = await self._escalated(user_client)
        await employee_client.post(f"/conversations/{conversation_id}/assign")
        other = await make_authenticated_client(
            UserRole.EMPLOYEE, enterprise_id=user_client.enterprise_id
        )

        response = await other.post(
            f"/conversations/{conversation_id}/reassign",
            json={"employee_id": other.user.id},
        )

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_admin_when_unassigning_another_agents_ticket_then_200(
        self, user_client, employee_client, make_authenticated_client
    ):
        """Previously impossible: `unassign` demanded the caller *be* the
        assignee, so a ticket held by someone who had gone home was stuck."""
        conversation_id = await self._escalated(user_client)
        await employee_client.post(f"/conversations/{conversation_id}/assign")
        admin = await make_authenticated_client(
            UserRole.ADMIN, enterprise_id=user_client.enterprise_id
        )

        response = await admin.post(f"/conversations/{conversation_id}/unassign")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["assigned_employee_id"], none())
        assert_that(response.json()["status"], equal_to("open"))

    @pytest.mark.asyncio
    async def test_given_employee_when_unassigning_another_agents_ticket_then_403(
        self, user_client, employee_client, make_authenticated_client
    ):
        conversation_id = await self._escalated(user_client)
        await employee_client.post(f"/conversations/{conversation_id}/assign")
        other = await make_authenticated_client(
            UserRole.EMPLOYEE, enterprise_id=user_client.enterprise_id
        )

        response = await other.post(f"/conversations/{conversation_id}/unassign")

        assert_that(response.status_code, equal_to(403))

    # --- C3: the race ---

    @pytest.mark.asyncio
    async def test_given_concurrent_assign_then_exactly_one_winner(
        self, user_client, make_authenticated_client
    ):
        """
        The guard is part of the update filter, not a read the service does
        first. With read-then-write both agents pass the "already assigned?"
        check and the second write silently wins.
        """
        import asyncio

        conversation_id = await self._escalated(user_client)
        first = await make_authenticated_client(
            UserRole.EMPLOYEE, enterprise_id=user_client.enterprise_id
        )
        second = await make_authenticated_client(
            UserRole.EMPLOYEE, enterprise_id=user_client.enterprise_id
        )

        responses = await asyncio.gather(
            first.post(f"/conversations/{conversation_id}/assign"),
            second.post(f"/conversations/{conversation_id}/assign"),
        )

        codes = sorted(r.status_code for r in responses)
        assert_that(codes, equal_to([200, 409]))

    # --- C4: audit ---

    @pytest.mark.asyncio
    async def test_given_assign_and_unassign_then_both_are_audited(
        self, user_client, employee_client, audit_db
    ):
        """Who was given access to which customer's conversation, and when, is
        exactly the question an audit log exists to answer."""
        conversation_id = await self._escalated(user_client)
        await employee_client.post(f"/conversations/{conversation_id}/assign")
        await employee_client.post(f"/conversations/{conversation_id}/unassign")

        records = (
            await audit_db["audit_log"]
            .find({"resource_id": conversation_id})
            .to_list(length=50)
        )
        actions = {record["action"] for record in records}

        assert "conversation.assign" in actions
        assert "conversation.unassign" in actions

    @pytest.mark.asyncio
    async def test_given_audit_record_then_carries_no_personal_data(
        self, user_client, employee_client, audit_db
    ):
        """`AuditRecord` is `extra="forbid"`, which mechanically prevents
        message text or a customer email riding along."""
        conversation_id = await self._escalated(user_client)
        await employee_client.post(f"/conversations/{conversation_id}/assign")

        record = await audit_db["audit_log"].find_one(
            {"resource_id": conversation_id, "action": "conversation.assign"}
        )

        assert record is not None
        assert "content" not in record
        assert "email" not in record
        assert "preview_text" not in record
