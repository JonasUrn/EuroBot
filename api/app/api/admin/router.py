from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.admin.auth_service import AdminAuthService
from app.api.admin.dependencies import (
    get_admin_auth_service,
    require_platform_admin,
)
from app.api.admin.enterprise_admin_service import EnterpriseAdminService
from app.api.admin.models import (
    AdminLoginRequest,
    AdminTokenPayload,
    AdminTokenResponse,
    CascadeDeleteResponse,
    EnterpriseDetail,
    EnterpriseSummary,
)
from app.api.infrastructure.rate_limit import admin_login_rate_limiter
from app.api.signup_codes.models import (
    SignupCodeCreate,
    SignupCodeResponse,
    SignupCodeWithRawResponse,
)
from app.api.signup_codes.service import SignupCodeService

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post(
    "/auth/login",
    response_model=AdminTokenResponse,
    dependencies=[Depends(admin_login_rate_limiter)],
)
async def admin_login(
    request: AdminLoginRequest,
    auth_service: Annotated[AdminAuthService, Depends(get_admin_auth_service)],
) -> AdminTokenResponse:
    return auth_service.login(email=request.email, password=request.password)


@router.get(
    "/enterprises",
    response_model=list[EnterpriseSummary],
    dependencies=[Depends(require_platform_admin)],
)
async def list_enterprises(
    service: Annotated[EnterpriseAdminService, Depends()],
) -> list[EnterpriseSummary]:
    return await service.list_enterprises()


@router.get(
    "/enterprises/{enterprise_id}",
    response_model=EnterpriseDetail,
    dependencies=[Depends(require_platform_admin)],
)
async def get_enterprise(
    enterprise_id: str,
    service: Annotated[EnterpriseAdminService, Depends()],
) -> EnterpriseDetail:
    return await service.get_detail(enterprise_id)


@router.delete(
    "/enterprises/{enterprise_id}",
    response_model=CascadeDeleteResponse,
    dependencies=[Depends(require_platform_admin)],
)
async def delete_enterprise(
    enterprise_id: str,
    service: Annotated[EnterpriseAdminService, Depends()],
) -> CascadeDeleteResponse:
    return await service.cascade_delete(enterprise_id)


@router.post(
    "/signup-codes",
    response_model=SignupCodeWithRawResponse,
)
async def create_signup_code(
    request: SignupCodeCreate,
    admin: Annotated[AdminTokenPayload, Depends(require_platform_admin)],
    service: Annotated[SignupCodeService, Depends()],
) -> SignupCodeWithRawResponse:
    return await service.create(
        created_by_email=admin.sub,
        notes=request.notes,
        max_active_companies_override=request.max_active_companies_override,
    )


@router.get(
    "/signup-codes",
    response_model=list[SignupCodeResponse],
    dependencies=[Depends(require_platform_admin)],
)
async def list_signup_codes(
    service: Annotated[SignupCodeService, Depends()],
    status: str = "all",
) -> list[SignupCodeResponse]:
    return await service.list_codes(status=status)


@router.delete(
    "/signup-codes/{code_id}",
    status_code=204,
    dependencies=[Depends(require_platform_admin)],
)
async def revoke_signup_code(
    code_id: str,
    service: Annotated[SignupCodeService, Depends()],
) -> None:
    await service.revoke(code_id)
