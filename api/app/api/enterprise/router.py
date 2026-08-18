from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.api.audit.models import AuditResourceType
from app.api.audit.service import AuditService
from app.api.auth.dependencies import (
    require_admin,
    require_employee,
    verify_enterprise_access,
)
from app.api.enterprise.models import EnterpriseCreate, EnterpriseResponse
from app.api.enterprise.service import EnterpriseService
from app.api.user.models import UserResponse

router = APIRouter(prefix="/enterprises", tags=["enterprises"])


@router.post("", response_model=EnterpriseResponse)
async def create_enterprise(
    enterprise_data: EnterpriseCreate,
    service: Annotated[EnterpriseService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_admin)],
) -> EnterpriseResponse:
    _ = current_user
    return await service.create(enterprise_data)


@router.get("/{enterprise_id}", response_model=EnterpriseResponse)
async def get_enterprise(
    # palieku enterprise_id paramu, nes pakeistu URL
    enterprise_id: str,
    service: Annotated[EnterpriseService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
    audit: Annotated[AuditService, Depends()],
) -> EnterpriseResponse:
    # The path param used to be ignored entirely and the caller's own enterprise
    # served regardless. That was safe but dishonest: it answered a question
    # nobody asked, so a caller probing other tenants' ids got 200s back and read
    # them as confirmation. Now the id is verified, which also gives Task E1 the
    # signal it needs for exactly that probing pattern.
    await verify_enterprise_access(
        resource_enterprise_id=enterprise_id,
        current_user=current_user,
        audit=audit,
        resource_type=AuditResourceType.ENTERPRISE,
        resource_id=enterprise_id,
    )
    enterprise = await service.get_by_id(current_user.enterprise_id)
    if not enterprise:
        raise HTTPException(status_code=404, detail="Enterprise not found")
    return enterprise
