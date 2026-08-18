"""
The Data & privacy tab reads these numbers rather than restating them, so what a
customer copies into their own privacy policy cannot drift from the TTL indexes
that actually enforce it.
"""

import pytest
from hamcrest import assert_that, equal_to, is_

from app.api.user.models import UserRole
from app.config import config


class TestPrivacyPosture:
    @pytest.mark.asyncio
    async def test_given_employee_when_read_then_returns_live_config(
        self, make_authenticated_client
    ):
        client = await make_authenticated_client(UserRole.EMPLOYEE)

        response = await client.get("/org-settings/privacy-posture")

        assert_that(response.status_code, is_(equal_to(200)))
        body = response.json()
        assert_that(
            body["retention_messages_days"],
            is_(equal_to(config["retention_messages_days"])),
        )
        assert_that(
            body["retention_conversations_days"],
            is_(equal_to(config["retention_conversations_days"])),
        )

    @pytest.mark.asyncio
    async def test_given_posture_then_conversations_outlive_messages(
        self, make_authenticated_client
    ):
        # The invariant the UI presents as a reason, asserted against what is
        # actually served rather than against the config it was read from.
        client = await make_authenticated_client(UserRole.EMPLOYEE)

        body = (await client.get("/org-settings/privacy-posture")).json()

        assert_that(
            body["retention_conversations_days"] > body["retention_messages_days"],
            is_(equal_to(True)),
        )

    @pytest.mark.asyncio
    async def test_given_posture_then_contains_no_personal_data(
        self, make_authenticated_client
    ):
        client = await make_authenticated_client(UserRole.EMPLOYEE)

        body = (await client.get("/org-settings/privacy-posture")).json()

        # It describes EuroBot's own posture. No customer identifiers belong in
        # it, and no API key or secret.
        for forbidden in ("api_key", "fernet", "secret", "email"):
            assert_that(forbidden in str(body).lower(), is_(equal_to(False)))

    @pytest.mark.asyncio
    async def test_given_unauthenticated_when_read_then_rejected(self, test_client):
        response = await test_client.get("/org-settings/privacy-posture")

        assert_that(response.status_code in (401, 403), is_(equal_to(True)))
