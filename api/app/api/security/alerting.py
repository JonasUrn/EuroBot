import logging
from abc import ABC, abstractmethod

import httpx

from app.api.security.models import SecurityIncident
from app.config import config

logger = logging.getLogger(__name__)

WEBHOOK_TIMEOUT_SECONDS = 5


def format_alert(incident: SecurityIncident, incident_id: str) -> str:
    """
    The alert text.

    Identifiers, counts and timestamps only -- the same discipline the audit log
    itself follows. An alert lands in a chat channel with far weaker access
    control than the database, so it must never carry message content, document
    text, or an email address.
    """
    return (
        f"[EuroBot security] {incident.signal} "
        f"({incident.observed_count} events, threshold {incident.threshold})\n"
        f"actor: {incident.actor_id or 'unknown'} ({incident.actor_type})\n"
        f"enterprise: {incident.enterprise_id or 'n/a'}\n"
        f"detected_at: {incident.detected_at.isoformat()}\n"
        f"incident: {incident_id}"
    )


class Alerter(ABC):
    @abstractmethod
    async def send(self, incident: SecurityIncident, incident_id: str) -> bool:
        """Returns whether the alert reached a human channel."""


class WebhookAlerter(Alerter):
    """
    Posts to a Slack or Discord incoming webhook.

    The two differ only in the JSON key they expect, so the host decides it
    rather than the operator having to set a second config var to describe a URL
    they already gave us.
    """

    def __init__(self, url: str):
        self.url = url

    def _payload(self, text: str) -> dict:
        key = "content" if "discord.com" in self.url else "text"
        return {key: text}

    async def send(self, incident: SecurityIncident, incident_id: str) -> bool:
        text = format_alert(incident, incident_id)
        try:
            async with httpx.AsyncClient(timeout=WEBHOOK_TIMEOUT_SECONDS) as client:
                response = await client.post(self.url, json=self._payload(text))
            response.raise_for_status()
            return True
        except Exception as error:
            # Type only, never the exception text: an httpx error can echo the
            # request body back, and the webhook URL is itself a secret.
            logger.error("Security alert webhook failed: %s", type(error).__name__)
            return False


class NullAlerter(Alerter):
    """
    Used when no webhook is configured. Logs loudly rather than failing, so a
    missing URL degrades detection to a log line instead of breaking the audit
    write that triggered it -- but the incident records `alert_delivered=False`
    so the gap is visible rather than mistaken for quiet.
    """

    async def send(self, incident: SecurityIncident, incident_id: str) -> bool:
        logger.error(
            "SECURITY INCIDENT %s (%s) but no SECURITY_ALERT_WEBHOOK_URL is "
            "configured -- nobody was notified. Incident id %s",
            incident.signal,
            incident.observed_count,
            incident_id,
        )
        return False


class OutboxAlerter(Alerter):
    """In-memory alerter for tests, mirroring `OutboxEmailSender`."""

    def __init__(self):
        self.sent: list[tuple[SecurityIncident, str]] = []

    async def send(self, incident: SecurityIncident, incident_id: str) -> bool:
        self.sent.append((incident, incident_id))
        return True


def get_alerter() -> Alerter:
    url = config["security_alert_webhook_url"]
    return WebhookAlerter(url) if url else NullAlerter()
