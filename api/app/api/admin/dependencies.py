from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.admin.auth_service import AdminAuthService
from app.api.admin.models import AdminTokenPayload

admin_security = HTTPBearer()


def get_admin_auth_service() -> AdminAuthService:
    return AdminAuthService()


async def require_platform_admin(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(admin_security)],
    auth_service: Annotated[AdminAuthService, Depends(get_admin_auth_service)],
) -> AdminTokenPayload:
    return auth_service.decode_token(credentials.credentials)
