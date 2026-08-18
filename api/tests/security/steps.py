from datetime import UTC, datetime

from app.api.audit.models import (
    GENESIS_HASH,
    AuditAction,
    AuditActorType,
    AuditRecord,
    AuditResourceType,
    AuditStatus,
)
from app.api.security.repository import SECURITY_INCIDENT_COLLECTION_NAME

ENTERPRISE_ID = "ent_security_1"
OTHER_ENTERPRISE_ID = "ent_security_2"


def make_audit_record(
    *,
    action: AuditAction,
    actor_id: str | None = "actor_1",
    actor_type: AuditActorType = AuditActorType.USER,
    status: AuditStatus = AuditStatus.SUCCESS,
    resource_type: AuditResourceType = AuditResourceType.DOCUMENT,
    resource_id: str = "res_1",
    enterprise_id: str | None = ENTERPRISE_ID,
    timestamp: datetime | None = None,
) -> AuditRecord:
    """
    A syntactically valid audit record for feeding the detectors directly.

    The hash is a placeholder: nothing on the detection path verifies the chain,
    and building a real one here would couple these tests to the hashing scheme
    that tests/audit already covers.
    """
    return AuditRecord(
        seq=1,
        chain_id=enterprise_id or "__platform__",
        timestamp=timestamp or datetime.now(UTC),
        actor_id=actor_id,
        actor_type=actor_type,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        enterprise_id=enterprise_id,
        status=status,
        records_purged=None,
        prev_hash=GENESIS_HASH,
        hash="0" * 64,
    )


async def incidents_in(db) -> list[dict]:
    return await db[SECURITY_INCIDENT_COLLECTION_NAME].find({}).to_list(length=None)
