from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.audit.models import (
    AuditAction,
    AuditResourceType,
    AuditStatus,
    actor_type_for_role,
)
from app.api.audit.service import AuditService
from app.api.auth.models import TokenPayload
from app.api.auth.service import AuthService
from app.api.user.models import UserResponse, UserRole
from app.api.user.service import UserService

security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    auth_service: Annotated[AuthService, Depends()],
    user_service: Annotated[UserService, Depends()],
) -> UserResponse:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    token = credentials.credentials
    payload = auth_service.decode_token(token)

    user = await user_service.get_by_id(payload.sub)

    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    return user


async def get_token_payload(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    auth_service: Annotated[AuthService, Depends()],
) -> TokenPayload:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    token = credentials.credentials
    return auth_service.decode_token(token)


def require_role(*allowed_roles: UserRole):
    async def role_checker(
        current_user: Annotated[UserResponse, Depends(get_current_user)],
    ) -> UserResponse:
        if current_user.role not in allowed_roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return current_user

    return role_checker


async def verify_enterprise_access(
    *,
    resource_enterprise_id: str | None,
    current_user: UserResponse,
    audit: AuditService,
    resource_type: AuditResourceType,
    resource_id: str,
    status_code: int = 403,
    detail: str = "Insufficient permissions",
) -> None:
    """
    Object-level authorization: does *this* record belong to the caller's tenant?

    `require_role` and friends answer "may this kind of user do this kind of
    thing" and stop there, which is why a role check alone lets an employee of
    tenant A fetch tenant B's record by guessing its id. Every endpoint that
    takes a resource id needs this check on top of the role check.

    The refusal is audited rather than silently 403'd. Guessing ids is an attack
    with a recognisable shape, and Task E1's `cross_tenant_attempt` detector
    escalates a single occurrence of the record written here.

    The record is filed under the *caller's* `enterprise_id`, not the target's.
    `chain_id` follows `enterprise_id`, so using the target would scatter one
    actor's probing across the chains of the tenants they probed and hide the
    pattern in the one place it is legible.

    `status_code` exists because a couple of endpoints deliberately answer 404
    instead of 403 so a caller cannot enumerate which ids exist. That is the
    stronger behaviour and should not be flattened to 403 just to share this
    helper -- the audit record is the part that has to be uniform.
    """
    if resource_enterprise_id == current_user.enterprise_id:
        return

    await audit.record_safe(
        action=AuditAction.ACCESS_CROSS_TENANT_DENIED,
        resource_type=resource_type,
        actor_id=current_user.id,
        actor_type=actor_type_for_role(current_user.role),
        resource_id=resource_id,
        enterprise_id=current_user.enterprise_id,
        status=AuditStatus.FAILURE,
    )
    raise HTTPException(status_code=status_code, detail=detail)


require_owner = require_role(UserRole.OWNER)
require_admin = require_role(UserRole.ADMIN, UserRole.OWNER)
require_employee = require_role(UserRole.EMPLOYEE, UserRole.ADMIN, UserRole.OWNER)
require_user = require_role(UserRole.USER)
require_anonymous = require_role(UserRole.ANONYMOUS)
require_user_or_anonymous = require_role(UserRole.USER, UserRole.ANONYMOUS)
require_authenticated = get_current_user
