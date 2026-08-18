import hashlib
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

# Chain used for events that belong to no single tenant: platform-admin actions
# and failed logins where the enterprise is not yet known.
PLATFORM_CHAIN_ID = "__platform__"

# prev_hash of the first record in a chain.
GENESIS_HASH = "0" * 64


class AuditAction(StrEnum):
    DOCUMENT_UPLOAD = "document.upload"
    DOCUMENT_UPDATE = "document.update"
    DOCUMENT_DELETE = "document.delete"
    DOCUMENT_READ = "document.read"
    DOCUMENT_LIST = "document.list"
    CONVERSATION_DELETE = "conversation.delete"
    CONVERSATION_READ_HISTORY = "conversation.read_history"
    # Staff read a transcript with the masked values hydrated back. Recorded
    # separately from a plain history read because it is the moment personal
    # data becomes visible to someone other than its subject.
    PII_REHYDRATE = "pii.rehydrate"
    ENTERPRISE_CASCADE_DELETE = "enterprise.cascade_delete"
    AUTH_LOGIN = "auth.login"
    AUTH_ADMIN_LOGIN = "auth.admin_login"
    CONSENT_GIVEN = "consent.given"
    CONSENT_WITHDRAWN = "consent.withdrawn"
    # Art. 15/20. A bulk read of everything held about one person, which is why
    # it is recorded even though the reader is the data subject.
    DATA_EXPORT = "data.export"
    # Art. 17. Writes a tombstone with per-collection counts.
    DATA_ERASURE = "data.erasure"
    # No longer emitted. The in-chat rights commands (/human, /mydata,
    # /deletemydata) were replaced by buttons in the settings popup, and the
    # export or erasure they lead to was always audited by the endpoint that
    # does the work rather than by this record.
    #
    # The member stays because the audit log is append-only and hash-chained:
    # historical records referencing "rights.command" must still deserialise,
    # or chain verification breaks on every log written before the change.
    RIGHTS_COMMAND = "rights.command"
    # Who was given access to which customer's conversation, and when. Every
    # other sensitive action in this enum was already chained; assignment was
    # the outlier, which is exactly the question an audit log exists to answer.
    # `AuditRecord` is `extra="forbid"`, so no message text or customer email
    # can ride along on these.
    CONVERSATION_ASSIGN = "conversation.assign"
    CONVERSATION_UNASSIGN = "conversation.unassign"
    CONVERSATION_REASSIGN = "conversation.reassign"
    # A caller passed a role check but asked for a resource belonging to another
    # tenant, and was refused. Always a FAILURE record: it describes an attempt,
    # never an access. This is the only audit action that should never appear in
    # normal operation, which is why Task E1 escalates a single occurrence.
    ACCESS_CROSS_TENANT_DENIED = "access.cross_tenant_denied"


class AuditResourceType(StrEnum):
    DOCUMENT = "document"
    CONVERSATION = "conversation"
    ENTERPRISE = "enterprise"
    USER = "user"
    COLLECTION = "collection"
    CONSENT = "consent"


class AuditActorType(StrEnum):
    USER = "user"
    ANONYMOUS = "anonymous"
    PLATFORM_ADMIN = "platform_admin"
    SYSTEM = "system"


class AuditStatus(StrEnum):
    SUCCESS = "success"
    FAILURE = "failure"


def platform_actor_id(email: str) -> str:
    """
    Pseudonymous, stable actor id for a platform admin.

    Platform admins are identified by email, and an email is personal data, so
    it must not be written into the audit log. Hashing keeps the id stable
    enough to group one admin's actions and to correlate with a known email
    during an investigation, without storing the address itself.
    """
    digest = hashlib.sha256(email.lower().strip().encode("utf-8")).hexdigest()
    return f"admin:{digest[:16]}"


def actor_type_for_role(role: str) -> AuditActorType:
    """Maps a `UserRole` value onto the audit actor taxonomy."""
    return AuditActorType.ANONYMOUS if str(role) == "anonymous" else AuditActorType.USER


class AuditRecord(BaseModel):
    """
    One audit-log entry.

    `extra="forbid"` is load-bearing rather than stylistic: it makes it a
    validation error for any call site to attach message text, file contents,
    email addresses or other personal data to an audit record. The field list
    below is the complete set of what may ever be written, and every field is
    an identifier, a count or a timestamp.
    """

    # `use_enum_values` keeps the enum fields as plain strings once validated, so
    # what is written to Mongo, what is read back, and what the hash is computed
    # over are byte-identical -- no reliance on how BSON happens to encode a
    # StrEnum.
    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    seq: int
    chain_id: str
    timestamp: datetime
    actor_id: str | None
    actor_type: AuditActorType
    action: AuditAction
    resource_type: AuditResourceType
    resource_id: str | None
    enterprise_id: str | None
    status: AuditStatus
    # Tombstone payload: collection name -> number of documents purged. Counts
    # only; never the identifiers or contents of what was purged.
    records_purged: dict[str, int] | None
    prev_hash: str
    hash: str


class AuditRecordResponse(BaseModel):
    seq: int
    chain_id: str
    timestamp: datetime
    actor_id: str | None
    actor_type: AuditActorType
    action: AuditAction
    resource_type: AuditResourceType
    resource_id: str | None
    enterprise_id: str | None
    status: AuditStatus
    records_purged: dict[str, int] | None
    prev_hash: str
    hash: str


class AuditLogPage(BaseModel):
    items: list[AuditRecordResponse]
    # seq to pass as `before_seq` for the next page; None when exhausted.
    next_cursor: int | None


class AuditChainVerification(BaseModel):
    chain_id: str
    valid: bool
    records_checked: int
    # seq of the first record that failed verification, if any.
    broken_at_seq: int | None
    reason: str | None
