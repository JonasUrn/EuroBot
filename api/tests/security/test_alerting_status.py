"""
Operator-facing alerting setup (platform-admin). The webhook is a
deployment-level setting, so these endpoints are deliberately not reachable by
a tenant owner, who could not act on them.
"""

import pytest
import pytest_asyncio
from hamcrest import assert_that, equal_to, has_key, is_, is_not

from app.api.audit.repository import AuditRepository
from app.api.security.alerting import (
    NullAlerter,
    OutboxAlerter,
    WebhookAlerter,
    alert_channel_name,
    get_alerter,
)
from app.api.security.repository import SecurityIncidentRepository
from app.api.security.service import SecurityIncidentService
from app.api.user.models import UserRole
from app.config import config


@pytest_asyncio.fixture
async def service(test_db, audit_db) -> SecurityIncidentService:
    return SecurityIncidentService(
        SecurityIncidentRepository(test_db), AuditRepository(audit_db), OutboxAlerter()
    )


class TestChannelDetection:
    def test_given_no_url_when_resolving_then_null_alerter(self):
        original = config.values["security_alert_webhook_url"]
        config.values["security_alert_webhook_url"] = ""
        try:
            assert_that(isinstance(get_alerter(), NullAlerter), is_(equal_to(True)))
            assert_that(alert_channel_name(), is_(equal_to("none")))
        finally:
            config.values["security_alert_webhook_url"] = original

    @pytest.mark.parametrize(
        ("url", "expected_key", "expected_channel"),
        [
            ("https://hooks.slack.com/services/T/B/x", "text", "slack"),
            ("https://discord.com/api/webhooks/1/x", "content", "discord"),
        ],
    )
    def test_given_url_when_building_payload_then_uses_hosts_key(
        self, url, expected_key, expected_channel
    ):
        # Slack and Discord differ only in the JSON key, so the host decides it
        # rather than the operator setting a second var to describe a URL they
        # already gave us.
        alerter = WebhookAlerter(url)

        assert_that(alerter._payload("hello"), has_key(expected_key))

        original = config.values["security_alert_webhook_url"]
        config.values["security_alert_webhook_url"] = url
        try:
            assert_that(alert_channel_name(), is_(equal_to(expected_channel)))
        finally:
            config.values["security_alert_webhook_url"] = original


class TestAlertingStatus:
    def test_given_status_when_read_then_never_contains_the_url(self, service):
        original = config.values["security_alert_webhook_url"]
        config.values["security_alert_webhook_url"] = (
            "https://hooks.slack.com/services/SECRET"
        )
        try:
            status = service.alerting_status()
        finally:
            config.values["security_alert_webhook_url"] = original

        # The URL is a credential: anyone holding it can post to the channel.
        assert_that("SECRET" in status.model_dump_json(), is_(equal_to(False)))
        assert_that(status.configured, is_(equal_to(True)))
        assert_that(status.channel, is_(equal_to("slack")))

    def test_given_unset_url_when_read_then_reports_not_configured(self, service):
        original = config.values["security_alert_webhook_url"]
        config.values["security_alert_webhook_url"] = ""
        try:
            status = service.alerting_status()
        finally:
            config.values["security_alert_webhook_url"] = original

        assert_that(status.configured, is_(equal_to(False)))
        assert_that(status.thresholds, is_not(equal_to({})))


class TestNullAlerterTest:
    @pytest.mark.asyncio
    async def test_given_no_webhook_when_testing_then_reports_failure(self):
        # A test that "succeeds" with no webhook configured would be the single
        # most misleading thing this feature could do.
        assert_that(await NullAlerter().send_test(), is_(equal_to(False)))


class TestEndpointAuthorization:
    @pytest.mark.asyncio
    async def test_given_workspace_owner_when_reading_status_then_unauthorized(
        self, make_authenticated_client
    ):
        # Platform-admin only: a tenant token must not reach it, even an owner's.
        owner = await make_authenticated_client(UserRole.OWNER)

        response = await owner.get("/admin/security/alerting")

        assert_that(response.status_code in (401, 403), is_(equal_to(True)))

    @pytest.mark.asyncio
    async def test_given_no_token_when_sending_test_alert_then_unauthorized(
        self, test_client
    ):
        response = await test_client.post("/admin/security/alerting/test")

        assert_that(response.status_code in (401, 403), is_(equal_to(True)))
