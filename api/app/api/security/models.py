from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from app.api.audit.models import AuditActorType


class SecuritySignal(StrEnum):
    """
    The detectable shapes of misuse. Each maps to a counter over audit actions;
    none of them inspects content, only the pattern of access.
    """

    # One actor reading an implausible number of documents or transcripts.
    BULK_READ = "bulk_read"
    # Repeated Art. 15 exports. One export is a right; a stream of them is
    # someone harvesting whole user files.
    REPEATED_EXPORT = "repeated_export"
    # Credential stuffing or brute force.
    FAILED_AUTH_SPIKE = "failed_auth_spike"
    # A caller who passed a role check asking for another tenant's record.
    CROSS_TENANT_ATTEMPT = "cross_tenant_attempt"
    # Platform-admin activity outside working hours -- the classic shape of a
    # compromised admin credential being used from another timezone.
    OFF_HOURS_ADMIN = "off_hours_admin"


class IncidentStatus(StrEnum):
    OPEN = "open"
    CLOSED = "closed"


class SecurityIncident(BaseModel):
    """
    One detected anomaly.

    Mirrors `AuditRecord`'s `extra="forbid"` for the same reason: an incident is
    forensic metadata about a pattern of access, and must never become a place
    where message text or personal data is copied for convenience. Every field
    is an identifier, a count, a status or a timestamp.

    Deliberately has no `created_at`. Every other collection uses that field as
    the anchor for a retention TTL, and an incident record must never acquire
    one -- it is the evidence that Art. 33 was complied with, so like the audit
    log it outlives what it describes.
    """

    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    signal: SecuritySignal
    # Awareness time. This is what starts the 72-hour Art. 33 clock, so it is
    # set once when the incident opens and never moved, even as the underlying
    # activity continues and `event_window_end` advances.
    detected_at: datetime
    # When the offending activity itself began and last continued. Distinct from
    # `detected_at` on purpose: an attack can predate its discovery, and the
    # regulator asks about both.
    event_window_start: datetime
    event_window_end: datetime
    actor_id: str | None
    actor_type: AuditActorType
    enterprise_id: str | None
    threshold: int
    observed_count: int
    status: IncidentStatus
    # Whether the alert actually reached the human channel. False here means the
    # webhook was unset or failed, and nobody was told.
    alert_delivered: bool


class SecurityIncidentResponse(BaseModel):
    id: str
    signal: SecuritySignal
    detected_at: datetime
    event_window_start: datetime
    event_window_end: datetime
    actor_id: str | None
    actor_type: AuditActorType
    enterprise_id: str | None
    threshold: int
    observed_count: int
    status: IncidentStatus
    alert_delivered: bool


class SecurityIncidentPage(BaseModel):
    items: list[SecurityIncidentResponse]
    next_cursor: str | None


class AlertingStatus(BaseModel):
    """
    Whether breach alerts can actually reach a human, for the operator setup UI.

    Deliberately never carries the webhook URL: it is a credential, and anyone
    holding it can post into the channel. `channel` says which service it points
    at so the operator can confirm they configured the one they meant, without
    the value leaving the server.
    """

    configured: bool
    channel: str
    cooldown_seconds: int
    thresholds: dict[str, int]
    working_hours: str
    timezone: str


class AlertTestResult(BaseModel):
    delivered: bool
    detail: str


class IncidentScope(BaseModel):
    """
    The Art. 33(3)(a) answer: how many records and how many tenants an actor
    touched in the incident window.

    Counts only. Naming the affected data subjects would turn the breach record
    into a second copy of the very data that may have been breached, which is
    the opposite of what a scope query is for. Investigators who need the
    identifiers query the audit log directly, under the RBAC that guards it.
    """

    incident_id: str
    actor_id: str | None
    window_start: datetime
    window_end: datetime
    total_records: int
    distinct_resources: int
    distinct_enterprises: int
    records_by_resource_type: dict[str, int]
