from unittest.mock import AsyncMock, MagicMock

from app.api.audit.models import AuditAction
from app.api.audit.repository import AUDIT_COLLECTION_NAME


def mock_audit_service() -> MagicMock:
    """A stand-in AuditService for unit tests that do not assert on auditing."""
    service = MagicMock()
    service.record = AsyncMock(return_value=None)
    service.record_safe = AsyncMock(return_value=None)
    return service


async def audit_records_for(audit_db, action: AuditAction) -> list[dict]:
    """Every record for one action, oldest first."""
    cursor = (
        audit_db[AUDIT_COLLECTION_NAME]
        .find({"action": str(action)}, projection={"_id": 0})
        .sort("seq", 1)
    )
    return await cursor.to_list(length=None)


async def all_audit_records(audit_db) -> list[dict]:
    cursor = audit_db[AUDIT_COLLECTION_NAME].find({}, projection={"_id": 0})
    return await cursor.to_list(length=None)
