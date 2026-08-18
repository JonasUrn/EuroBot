import logging
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends

from app.api.audit.models import (
    AuditAction,
    AuditActorType,
    AuditRecord,
    AuditStatus,
)
from app.api.audit.repository import AuditRepository
from app.api.security.alerting import Alerter, alert_channel_name, get_alerter
from app.api.security.detector import AnomalyDetector, is_off_hours
from app.api.security.models import (
    AlertingStatus,
    IncidentScope,
    IncidentStatus,
    SecurityIncident,
    SecuritySignal,
)
from app.api.security.repository import SecurityIncidentRepository
from app.config import config

logger = logging.getLogger(__name__)

# Reads that expose content. A high rate of these from one actor is the shape of
# an insider or a stolen session scraping the knowledge base or transcripts.
_BULK_READ_ACTIONS = {
    AuditAction.DOCUMENT_READ,
    AuditAction.DOCUMENT_LIST,
    AuditAction.CONVERSATION_READ_HISTORY,
    AuditAction.PII_REHYDRATE,
}

_AUTH_ACTIONS = {AuditAction.AUTH_LOGIN, AuditAction.AUTH_ADMIN_LOGIN}


def _rules() -> dict[SecuritySignal, tuple[int, int]]:
    """
    signal -> (threshold, window_seconds), all config-driven.

    The numbers are deliberately loose starting points chosen without production
    traffic to tune against; a detector that cries wolf gets ignored, and an
    ignored detector is worse than none. `cross_tenant_attempt` is the exception
    at a threshold of 1 -- it is the one signal that should never fire even once
    in normal operation, because every legitimate caller stays inside its tenant.
    """
    return {
        SecuritySignal.BULK_READ: (
            config["security_bulk_read_threshold"],
            config["security_bulk_read_window_seconds"],
        ),
        SecuritySignal.REPEATED_EXPORT: (
            config["security_repeated_export_threshold"],
            config["security_repeated_export_window_seconds"],
        ),
        SecuritySignal.FAILED_AUTH_SPIKE: (
            config["security_failed_auth_threshold"],
            config["security_failed_auth_window_seconds"],
        ),
        SecuritySignal.CROSS_TENANT_ATTEMPT: (1, 60),
        SecuritySignal.OFF_HOURS_ADMIN: (1, 60),
    }


# Process-wide, like the limiters in infrastructure/rate_limit.py. FastAPI would
# otherwise build a fresh detector per request and every window would be empty.
detector = AnomalyDetector(_rules())


def signals_for(record: AuditRecord) -> list[SecuritySignal]:
    """
    Which signals one audit record contributes to. A record can feed more than
    one -- a platform admin bulk-reading at 3am is both.

    `AuditRecord` uses `use_enum_values`, so the fields compare as plain strings.
    """
    signals: list[SecuritySignal] = []

    if record.action == AuditAction.ACCESS_CROSS_TENANT_DENIED:
        signals.append(SecuritySignal.CROSS_TENANT_ATTEMPT)
    if record.action in _AUTH_ACTIONS and record.status == AuditStatus.FAILURE:
        signals.append(SecuritySignal.FAILED_AUTH_SPIKE)
    if record.action == AuditAction.DATA_EXPORT:
        signals.append(SecuritySignal.REPEATED_EXPORT)
    if record.action in _BULK_READ_ACTIONS:
        signals.append(SecuritySignal.BULK_READ)
    if record.actor_type == AuditActorType.PLATFORM_ADMIN and is_off_hours(
        record.timestamp
    ):
        signals.append(SecuritySignal.OFF_HOURS_ADMIN)

    return signals


class SecurityIncidentService:
    def __init__(
        self,
        repository: Annotated[SecurityIncidentRepository, Depends()],
        audit_repository: Annotated[AuditRepository, Depends()],
        # Via Depends rather than a bare default: FastAPI inspects every
        # __init__ param of a class dependency, and a plain `Alerter | None`
        # would be read as a request field of an un-modellable type. The `= None`
        # keeps direct construction working in tests, which pass an OutboxAlerter.
        alerter: Annotated[Alerter, Depends(get_alerter)] = None,
    ):
        self.repository = repository
        self.audit_repository = audit_repository
        self.alerter = alerter or get_alerter()

    async def evaluate(self, record: AuditRecord) -> list[str]:
        """
        Feed one audit record to the detectors. Returns the ids of incidents
        opened or extended, which is what the tests assert on.

        Called from `AuditService.record` after the append succeeds. It must stay
        cheap and must not raise into that caller -- see the wrapper there.
        """
        incident_ids: list[str] = []
        for signal in signals_for(record):
            breach = detector.observe(signal, record.actor_id)
            if breach is None:
                continue
            count, window_start_epoch = breach
            incident_id = await self._open_or_extend(
                signal=signal,
                record=record,
                count=count,
                window_start=datetime.fromtimestamp(window_start_epoch, UTC),
            )
            incident_ids.append(incident_id)
        return incident_ids

    async def _open_or_extend(
        self,
        *,
        signal: SecuritySignal,
        record: AuditRecord,
        count: int,
        window_start: datetime,
    ) -> str:
        existing = await self.repository.find_open(signal, record.actor_id)
        if existing:
            # Extend rather than open a second incident: `detected_at` is the
            # awareness timestamp the 72h Art. 33 clock runs from, and restarting
            # it on every subsequent event would keep resetting the deadline the
            # regulator holds us to.
            observed = existing["observed_count"] + 1
            await self.repository.extend(
                existing["id"],
                event_window_end=record.timestamp,
                observed_count=observed,
            )
            incident_id = existing["id"]
            incident = SecurityIncident(
                **{
                    **_strip_id(existing),
                    "observed_count": observed,
                    "event_window_end": record.timestamp,
                }
            )
        else:
            incident = SecurityIncident(
                signal=signal,
                detected_at=datetime.now(UTC),
                event_window_start=window_start,
                event_window_end=record.timestamp,
                actor_id=record.actor_id,
                actor_type=record.actor_type,
                enterprise_id=record.enterprise_id,
                threshold=detector.rules[signal][0],
                observed_count=count,
                status=IncidentStatus.OPEN,
                alert_delivered=False,
            )
            created = await self.repository.insert(incident)
            incident_id = created["id"]

        if detector.should_alert(
            signal, record.actor_id, config["security_alert_cooldown_seconds"]
        ):
            delivered = await self.alerter.send(incident, incident_id)
            if delivered:
                await self.repository.update(incident_id, {"alert_delivered": True})
        return incident_id

    async def list_incidents(
        self, *, enterprise_id: str | None, limit: int, before_id: str | None = None
    ) -> list[dict]:
        return await self.repository.find_page(
            enterprise_id=enterprise_id, limit=limit, before_id=before_id
        )

    def alerting_status(self) -> AlertingStatus:
        """Configuration summary for the operator setup UI. Never the URL."""
        return AlertingStatus(
            configured=bool(config["security_alert_webhook_url"]),
            channel=alert_channel_name(),
            cooldown_seconds=config["security_alert_cooldown_seconds"],
            thresholds={
                str(signal): threshold
                for signal, (threshold, _) in detector.rules.items()
            },
            working_hours=(
                f"{config['security_working_hours_start']:02d}:00"
                f"-{config['security_working_hours_end']:02d}:00"
            ),
            timezone=config["security_off_hours_timezone"],
        )

    async def send_test_alert(self) -> bool:
        return await self.alerter.send_test()

    async def get_incident(self, incident_id: str) -> dict | None:
        return await self.repository.get_by_id(incident_id)

    async def scope_for(self, incident_id: str) -> IncidentScope | None:
        """
        The Art. 33 scope answer for one incident: how much was touched, over how
        many tenants, in the incident's own event window.
        """
        incident = await self.repository.get_by_id(incident_id)
        if not incident:
            return None

        scope = await self.audit_repository.scope_for_actor(
            incident["actor_id"],
            incident["event_window_start"],
            incident["event_window_end"],
        )
        return IncidentScope(
            incident_id=incident_id,
            actor_id=incident["actor_id"],
            window_start=incident["event_window_start"],
            window_end=incident["event_window_end"],
            **scope,
        )


def _strip_id(doc: dict) -> dict:
    """`SecurityIncident` forbids extra fields, so the stored id must come off."""
    return {key: value for key, value in doc.items() if key != "id"}
