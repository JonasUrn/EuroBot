from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.audit.models import (
    AuditAction,
    AuditChainVerification,
    AuditLogPage,
    AuditRecordResponse,
    AuditResourceType,
)
from app.api.audit.service import AuditService
from app.api.auth.dependencies import require_owner
from app.api.user.models import UserResponse

router = APIRouter(prefix="/audit-log", tags=["audit"])


@router.get("", response_model=AuditLogPage)
async def list_audit_log(
    service: Annotated[AuditService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_owner)],
    action: AuditAction | None = None,
    resource_type: AuditResourceType | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    before_seq: int | None = Query(default=None, ge=1),
) -> AuditLogPage:
    # enterprise_id comes from the caller's token, never from the request, so an
    # owner cannot read another tenant's chain by supplying an id.
    records = await service.list_records(
        chain_id=current_user.enterprise_id,
        action=action,
        resource_type=resource_type,
        start=start,
        end=end,
        limit=limit,
        before_seq=before_seq,
    )
    items = [AuditRecordResponse(**record) for record in records]
    return AuditLogPage(
        items=items,
        next_cursor=items[-1].seq if len(items) == limit else None,
    )


@router.get("/verify", response_model=AuditChainVerification)
async def verify_audit_log(
    service: Annotated[AuditService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_owner)],
) -> AuditChainVerification:
    return await service.verify_chain(current_user.enterprise_id)
