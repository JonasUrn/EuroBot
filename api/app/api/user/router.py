from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response

from app.api.audit.models import AuditResourceType
from app.api.audit.service import AuditService
from app.api.auth.dependencies import (
    require_authenticated,
    require_employee,
    verify_enterprise_access,
)
from app.api.infrastructure.email_invites.service import EmailInviteService
from app.api.infrastructure.rate_limit import data_rights_rate_limiter
from app.api.user.data_rights_models import (
    DataExport,
    ErasureRequest,
    ErasureResponse,
    ErasureTokenResponse,
)
from app.api.user.data_rights_service import DataRightsService
from app.api.user.models import (
    UserCreate,
    UserInviteCreate,
    UserResponse,
    UserRole,
    UserStatus,
)
from app.api.user.service import UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.post("", response_model=UserResponse)
async def create_user(
    user_data: UserInviteCreate,
    service: Annotated[UserService, Depends()],
    email_invite_service: Annotated[EmailInviteService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
) -> UserResponse:
    existing = await service.get_by_email(user_data.email)
    if existing:
        raise HTTPException(status_code=409, detail="Email already exists")
    if current_user.enterprise_id != user_data.enterprise_id:
        raise HTTPException(
            status_code=403, detail="Cannot invite to another organization"
        )
    created_user = await service.create(
        UserCreate(
            email=user_data.email,
            role=user_data.role,
            enterprise_id=user_data.enterprise_id,
            password=None,
            status=UserStatus.PENDING,
        )
    )
    await email_invite_service.send_invite_email(created_user.id, created_user.email)
    return created_user


@router.get("/organization/{enterprise_id}", response_model=list[UserResponse])
async def get_users_by_organization(
    enterprise_id: str,
    service: Annotated[UserService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
) -> list[UserResponse]:
    if current_user.enterprise_id != enterprise_id:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    return await service.get_by_enterprise_id(enterprise_id)


# The three `/users/me/...` routes below must stay above `/users/{user_id}`.
# FastAPI matches in declaration order, so if they moved down, "me" would be
# read as a user id and the data-rights endpoints would 404 behind a lookup.


@router.get(
    "/me/export",
    response_model=DataExport,
    dependencies=[Depends(data_rights_rate_limiter)],
)
async def export_my_data(
    service: Annotated[DataRightsService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_authenticated)],
) -> DataExport:
    return await service.export(current_user)


@router.post(
    "/me/data/erasure-token",
    response_model=ErasureTokenResponse,
    dependencies=[Depends(data_rights_rate_limiter)],
)
async def request_erasure_token(
    service: Annotated[DataRightsService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_authenticated)],
) -> ErasureTokenResponse:
    return await service.issue_erasure_token(current_user)


@router.delete(
    "/me/data",
    response_model=ErasureResponse,
    dependencies=[Depends(data_rights_rate_limiter)],
)
async def erase_my_data(
    data: ErasureRequest,
    service: Annotated[DataRightsService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_authenticated)],
) -> ErasureResponse:
    deleted = await service.erase(
        current_user, confirmation_token=data.confirmation_token
    )
    return ErasureResponse(deleted=deleted)


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: str,
    service: Annotated[UserService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
    audit: Annotated[AuditService, Depends()],
) -> UserResponse:
    user = await service.get_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    await verify_enterprise_access(
        resource_enterprise_id=user.enterprise_id,
        current_user=current_user,
        audit=audit,
        resource_type=AuditResourceType.USER,
        resource_id=user_id,
    )
    return user


@router.delete("/{user_id}", status_code=204)
async def delete_user(
    user_id: str,
    service: Annotated[UserService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
    audit: Annotated[AuditService, Depends()],
) -> Response:
    user = await service.get_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    await verify_enterprise_access(
        resource_enterprise_id=user.enterprise_id,
        current_user=current_user,
        audit=audit,
        resource_type=AuditResourceType.USER,
        resource_id=user_id,
    )
    if user.role == UserRole.OWNER:
        raise HTTPException(status_code=403, detail="Cannot delete the owner")
    await service.delete(user_id)
    return Response(status_code=204)
