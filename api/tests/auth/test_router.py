import hashlib
import re
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from hamcrest import assert_that, equal_to, has_key, none

from app.api.user.models import UserRole
from app.config import config
from tests.auth.steps import (
    AnonymousAuthRequestBuilder,
    CustomerRegisterRequestBuilder,
    LoginRequestBuilder,
    RegisterRequestBuilder,
)


class TestAuthRouter:
    @pytest.mark.asyncio
    async def test_given_valid_data_when_register_then_returns_token(self, test_client):
        data = (
            RegisterRequestBuilder()
            .with_company_name("Test Corp")
            .with_admin_email("admin@testcorp.com")
            .build()
        )

        response = await test_client.post("/auth/register", json=data)

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json(), has_key("access_token"))
        assert_that(response.json()["token_type"], equal_to("bearer"))

    @pytest.mark.asyncio
    async def test_given_duplicate_company_when_register_then_returns_409(
        self, test_client
    ):
        data = (
            RegisterRequestBuilder()
            .with_company_name("Duplicate Corp")
            .with_admin_email("admin1@duplicate.com")
            .build()
        )
        await test_client.post("/auth/register", json=data)

        data2 = (
            RegisterRequestBuilder()
            .with_company_name("Duplicate Corp")
            .with_admin_email("admin2@duplicate.com")
            .build()
        )
        response = await test_client.post("/auth/register", json=data2)

        assert_that(response.status_code, equal_to(409))

    @pytest.mark.asyncio
    async def test_given_duplicate_email_when_register_then_returns_409(
        self, test_client
    ):
        data = (
            RegisterRequestBuilder()
            .with_company_name("Company A")
            .with_admin_email("duplicate@test.com")
            .build()
        )
        await test_client.post("/auth/register", json=data)

        data2 = (
            RegisterRequestBuilder()
            .with_company_name("Company B")
            .with_admin_email("duplicate@test.com")
            .build()
        )
        response = await test_client.post("/auth/register", json=data2)

        assert_that(response.status_code, equal_to(409))

    @pytest.mark.asyncio
    async def test_given_valid_credentials_when_login_then_returns_token(
        self, test_client
    ):
        register_data = (
            RegisterRequestBuilder()
            .with_company_name("Login Test Corp")
            .with_admin_email("logintest@test.com")
            .with_admin_password("TestPassword123!")
            .build()
        )
        await test_client.post("/auth/register", json=register_data)

        login_data = (
            LoginRequestBuilder()
            .with_email("logintest@test.com")
            .with_password("TestPassword123!")
            .build()
        )
        response = await test_client.post("/auth/login", json=login_data)

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json(), has_key("access_token"))
        assert_that(response.json()["token_type"], equal_to("bearer"))

    @pytest.mark.asyncio
    async def test_given_invalid_email_when_login_then_returns_401(self, test_client):
        login_data = (
            LoginRequestBuilder()
            .with_email("nonexistent@test.com")
            .with_password("SomePassword123!")
            .build()
        )

        response = await test_client.post("/auth/login", json=login_data)

        assert_that(response.status_code, equal_to(401))
        assert_that(response.json()["detail"], equal_to("Invalid email or password"))

    @pytest.mark.asyncio
    async def test_given_invalid_password_when_login_then_returns_401(
        self, test_client
    ):
        register_data = (
            RegisterRequestBuilder()
            .with_company_name("Password Test Corp")
            .with_admin_email("pwdtest@test.com")
            .with_admin_password("CorrectPassword123!")
            .build()
        )
        await test_client.post("/auth/register", json=register_data)

        login_data = (
            LoginRequestBuilder()
            .with_email("pwdtest@test.com")
            .with_password("WrongPassword123!")
            .build()
        )
        response = await test_client.post("/auth/login", json=login_data)

        assert_that(response.status_code, equal_to(401))
        assert_that(response.json()["detail"], equal_to("Invalid email or password"))


class TestCustomerRegisterRouter:
    async def _create_enterprise(self, test_client) -> str:
        register_data = (
            RegisterRequestBuilder()
            .with_company_name("Customer Test Corp")
            .with_admin_email("owner@customertest.com")
            .build()
        )
        response = await test_client.post("/auth/register", json=register_data)
        import jwt

        from app.config import config

        payload = jwt.decode(
            response.json()["access_token"],
            config["jwt_secret_key"],
            algorithms=[config["jwt_algorithm"]],
        )
        return payload["enterprise_id"]

    @pytest.mark.asyncio
    async def test_given_valid_data_when_register_customer_then_returns_token(
        self, test_client
    ):
        enterprise_id = await self._create_enterprise(test_client)
        data = CustomerRegisterRequestBuilder().with_email("customer1@test.com").build()

        response = await test_client.post(
            f"/auth/register/customer?enterprise_id={enterprise_id}", json=data
        )

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json(), has_key("access_token"))
        assert_that(response.json()["token_type"], equal_to("bearer"))

    @pytest.mark.asyncio
    async def test_given_duplicate_email_when_register_customer_then_returns_409(
        self, test_client
    ):
        enterprise_id = await self._create_enterprise(test_client)
        data = (
            CustomerRegisterRequestBuilder()
            .with_email("duplicate_customer@test.com")
            .build()
        )
        await test_client.post(
            f"/auth/register/customer?enterprise_id={enterprise_id}", json=data
        )

        response = await test_client.post(
            f"/auth/register/customer?enterprise_id={enterprise_id}", json=data
        )

        assert_that(response.status_code, equal_to(409))
        assert_that(response.json()["detail"], equal_to("Email already exists"))

    @pytest.mark.asyncio
    async def test_given_valid_customer_when_register_then_jwt_has_no_enterprise_id(
        self, test_client
    ):
        import jwt

        from app.config import config

        data = CustomerRegisterRequestBuilder().with_email("customer2@test.com").build()

        response = await test_client.post("/auth/register/customer", json=data)

        assert_that(response.status_code, equal_to(200))
        payload = jwt.decode(
            response.json()["access_token"],
            config["jwt_secret_key"],
            algorithms=[config["jwt_algorithm"]],
        )
        assert_that(payload.get("enterprise_id"), equal_to(None))


class TestAnonymousAuthRouter:
    @pytest.mark.asyncio
    async def test_given_valid_enterprise_when_create_anonymous_then_returns_token(
        self, test_client, enterprise_id
    ):
        data = AnonymousAuthRequestBuilder().with_enterprise_id(enterprise_id).build()

        response = await test_client.post("/auth/anonymous", json=data)

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json(), has_key("access_token"))
        assert_that(response.json()["token_type"], equal_to("bearer"))

    @pytest.mark.asyncio
    async def test_given_valid_enterprise_when_create_anonymous_then_jwt_has_anonymous_role(
        self, test_client, enterprise_id
    ):
        data = AnonymousAuthRequestBuilder().with_enterprise_id(enterprise_id).build()

        response = await test_client.post("/auth/anonymous", json=data)

        payload = jwt.decode(
            response.json()["access_token"],
            config["jwt_secret_key"],
            algorithms=[config["jwt_algorithm"]],
        )
        assert_that(payload["role"], equal_to(UserRole.ANONYMOUS))
        assert_that(payload["enterprise_id"], equal_to(enterprise_id))
        assert_that(payload.get("email"), none())

    @pytest.mark.asyncio
    async def test_given_valid_enterprise_when_create_anonymous_then_jwt_expires_in_one_hour(
        self, test_client, enterprise_id
    ):
        data = AnonymousAuthRequestBuilder().with_enterprise_id(enterprise_id).build()

        response = await test_client.post("/auth/anonymous", json=data)

        payload = jwt.decode(
            response.json()["access_token"],
            config["jwt_secret_key"],
            algorithms=[config["jwt_algorithm"]],
        )
        token_lifetime_minutes = (payload["exp"] - payload["iat"]) / 60
        assert_that(
            token_lifetime_minutes,
            equal_to(float(config["jwt_anonymous_expiration_minutes"])),
        )

    @pytest.mark.asyncio
    async def test_given_nonexistent_enterprise_when_create_anonymous_then_returns_404(
        self, test_client
    ):
        data = (
            AnonymousAuthRequestBuilder().with_enterprise_id("nonexistent_id").build()
        )

        response = await test_client.post("/auth/anonymous", json=data)

        assert_that(response.status_code, equal_to(404))
        assert_that(response.json()["detail"], equal_to("Enterprise not found"))

    @pytest.mark.asyncio
    async def test_given_missing_enterprise_id_when_create_anonymous_then_returns_422(
        self, test_client
    ):
        response = await test_client.post("/auth/anonymous", json={})

        assert_that(response.status_code, equal_to(422))

    @pytest.mark.asyncio
    async def test_given_anonymous_token_when_access_user_only_route_then_returns_403(
        self, test_client, anonymous_client
    ):
        response = await anonymous_client.get(
            f"/users/organization/{anonymous_client.enterprise_id}"
        )

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_opt_in_when_creating_browser_session_then_stores_only_hash(
        self, anonymous_client, test_db
    ):
        response = await anonymous_client.post("/auth/anonymous/browser-session")

        assert_that(response.status_code, equal_to(200))
        browser_token = response.json()["browser_token"]
        stored = await test_db["anonymous_browser_sessions"].find_one(
            {"user_id": anonymous_client.user.id}
        )
        assert_that(
            stored["token_hash"],
            equal_to(hashlib.sha256(browser_token.encode()).hexdigest()),
        )
        assert_that(stored.get("browser_token"), none())
        assert_that(stored["enterprise_id"], equal_to(anonymous_client.enterprise_id))
        assert_that(
            stored["policy_version"], equal_to(config["privacy_policy_version"])
        )

    @pytest.mark.asyncio
    async def test_given_valid_browser_session_when_resuming_then_rotates_token(
        self, anonymous_client, test_client, test_db
    ):
        created = await anonymous_client.post("/auth/anonymous/browser-session")
        original_token = created.json()["browser_token"]

        resumed = await test_client.post(
            "/auth/anonymous/resume",
            json={
                "enterprise_id": anonymous_client.enterprise_id,
                "browser_token": original_token,
            },
        )

        assert_that(resumed.status_code, equal_to(200))
        assert_that(resumed.json(), has_key("access_token"))
        rotated_token = resumed.json()["browser_token"]
        assert_that(rotated_token == original_token, equal_to(False))
        stored = await test_db["anonymous_browser_sessions"].find_one(
            {"user_id": anonymous_client.user.id}
        )
        assert_that(
            stored["token_hash"],
            equal_to(hashlib.sha256(rotated_token.encode()).hexdigest()),
        )

        replay = await test_client.post(
            "/auth/anonymous/resume",
            json={
                "enterprise_id": anonymous_client.enterprise_id,
                "browser_token": original_token,
            },
        )
        assert_that(replay.status_code, equal_to(401))

    @pytest.mark.asyncio
    async def test_given_expired_or_wrong_enterprise_browser_session_then_rejects(
        self, anonymous_client, test_client, test_db
    ):
        created = await anonymous_client.post("/auth/anonymous/browser-session")
        browser_token = created.json()["browser_token"]

        wrong_enterprise = await test_client.post(
            "/auth/anonymous/resume",
            json={
                "enterprise_id": "different-enterprise",
                "browser_token": browser_token,
            },
        )
        assert_that(wrong_enterprise.status_code, equal_to(401))

        await test_db["anonymous_browser_sessions"].update_one(
            {"user_id": anonymous_client.user.id},
            {"$set": {"expires_at": datetime.now(UTC) - timedelta(minutes=1)}},
        )

        expired = await test_client.post(
            "/auth/anonymous/resume",
            json={
                "enterprise_id": anonymous_client.enterprise_id,
                "browser_token": browser_token,
            },
        )
        assert_that(expired.status_code, equal_to(401))

    @pytest.mark.asyncio
    async def test_given_browser_session_when_revoked_then_cannot_resume(
        self, anonymous_client, test_client
    ):
        created = await anonymous_client.post("/auth/anonymous/browser-session")
        browser_token = created.json()["browser_token"]

        revoked = await anonymous_client.request(
            "DELETE",
            "/auth/anonymous/browser-session",
            json={"browser_token": browser_token},
        )
        assert_that(revoked.status_code, equal_to(204))

        resumed = await test_client.post(
            "/auth/anonymous/resume",
            json={
                "enterprise_id": anonymous_client.enterprise_id,
                "browser_token": browser_token,
            },
        )
        assert_that(resumed.status_code, equal_to(401))


class TestPasswordFlowsRouter:
    @staticmethod
    def _extract_token(body: str) -> str:
        match = re.search(r"token=([A-Za-z0-9_-]+)", body)
        return match.group(1) if match else ""

    @pytest.mark.asyncio
    async def test_given_existing_email_when_forgot_password_then_returns_204_and_sends_email(
        self, test_client, test_db
    ):
        register_data = (
            RegisterRequestBuilder()
            .with_company_name("Forgot Password Corp")
            .with_admin_email("forgot_existing@test.com")
            .build()
        )
        await test_client.post("/auth/register", json=register_data)

        response = await test_client.post(
            "/auth/forgot-password", json={"email": "forgot_existing@test.com"}
        )

        assert_that(response.status_code, equal_to(204))
        outbox_doc = await test_db["email_outbox"].find_one(
            {"to_email": "forgot_existing@test.com"}
        )
        assert_that(outbox_doc is not None, equal_to(True))

    @pytest.mark.asyncio
    async def test_given_nonexistent_email_when_forgot_password_then_returns_404_and_sends_nothing(
        self, test_client, test_db
    ):
        response = await test_client.post(
            "/auth/forgot-password", json={"email": "nope@test.com"}
        )

        assert_that(response.status_code, equal_to(404))
        assert_that(response.json()["detail"], equal_to("Email does not exist"))
        outbox_doc = await test_db["email_outbox"].find_one(
            {"to_email": "nope@test.com"}
        )
        assert_that(outbox_doc, equal_to(None))

    @pytest.mark.asyncio
    async def test_given_valid_reset_token_when_reset_password_without_privacy_accepted_then_returns_204(
        self, test_client, test_db
    ):
        register_data = (
            RegisterRequestBuilder()
            .with_company_name("Reset Password Corp")
            .with_admin_email("reset_no_privacy@test.com")
            .build()
        )
        await test_client.post("/auth/register", json=register_data)
        await test_client.post(
            "/auth/forgot-password", json={"email": "reset_no_privacy@test.com"}
        )
        outbox_doc = await test_db["email_outbox"].find_one(
            {"to_email": "reset_no_privacy@test.com"},
            sort=[("_id", -1)],
        )
        token = self._extract_token(outbox_doc["body"])

        response = await test_client.post(
            "/auth/reset-password",
            json={"token": token, "password": "NewPassword123!"},
        )

        assert_that(response.status_code, equal_to(204))

    @pytest.mark.asyncio
    async def test_given_pending_invited_user_when_accept_invite_then_user_can_login(
        self, employee_client, test_db, test_client
    ):
        invite_data = {
            "email": "invite_accept_router@test.com",
            "role": "employee",
            "enterprise_id": employee_client.enterprise_id,
        }
        create_response = await employee_client.post("/users", json=invite_data)
        assert_that(create_response.status_code, equal_to(200))

        outbox_doc = await test_db["email_outbox"].find_one(
            {"to_email": "invite_accept_router@test.com"},
            sort=[("_id", -1)],
        )
        assert_that(outbox_doc is not None, equal_to(True))
        token = self._extract_token(outbox_doc["body"])
        assert_that(token == "", equal_to(False))

        accept_response = await test_client.post(
            "/auth/accept-invite",
            json={
                "token": token,
                "password": "InvitePassword123!",
                "privacy_accepted": True,
            },
        )
        assert_that(accept_response.status_code, equal_to(204))

        login_response = await test_client.post(
            "/auth/login",
            json={
                "email": "invite_accept_router@test.com",
                "password": "InvitePassword123!",
            },
        )
        assert_that(login_response.status_code, equal_to(200))
