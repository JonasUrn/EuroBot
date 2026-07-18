from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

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


require_owner = require_role(UserRole.OWNER)
require_admin = require_role(UserRole.ADMIN, UserRole.OWNER)
require_employee = require_role(UserRole.EMPLOYEE, UserRole.ADMIN, UserRole.OWNER)
require_user = require_role(UserRole.USER)
require_anonymous = require_role(UserRole.ANONYMOUS)
require_user_or_anonymous = require_role(UserRole.USER, UserRole.ANONYMOUS)
require_authenticated = get_current_user
