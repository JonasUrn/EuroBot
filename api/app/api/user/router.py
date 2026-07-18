from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response

from app.api.auth.dependencies import require_employee
from app.api.infrastructure.email_invites.service import EmailInviteService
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


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: str,
    service: Annotated[UserService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
) -> UserResponse:
    user = await service.get_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.delete("/{user_id}", status_code=204)
async def delete_user(
    user_id: str,
    service: Annotated[UserService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
) -> Response:
    user = await service.get_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.enterprise_id != current_user.enterprise_id:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    if user.role == UserRole.OWNER:
        raise HTTPException(status_code=403, detail="Cannot delete the owner")
    await service.delete(user_id)
    return Response(status_code=204)
