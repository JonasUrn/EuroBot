from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.api.auth.dependencies import require_admin, require_employee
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
) -> EnterpriseResponse:
    enterprise = await service.get_by_id(current_user.enterprise_id)
    if not enterprise:
        raise HTTPException(status_code=404, detail="Enterprise not found")
    return enterprise
