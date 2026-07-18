from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.auth.dependencies import require_admin, require_employee
from app.api.enterprise_settings.models import (
    OrgSettingsApiKeyPatch,
    OrgSettingsPatch,
    OrgSettingsPublicResponse,
    OrgSettingsResponse,
    UsageSummaryResponse,
    WidgetOriginsRequest,
)
from app.api.enterprise_settings.service import OrgSettingsService
from app.api.infrastructure.rate_limit import public_rate_limiter
from app.api.user.models import UserResponse

router = APIRouter(prefix="/org-settings", tags=["org-settings"])


@router.get(
    "/public",
    response_model=list[OrgSettingsPublicResponse],
    dependencies=[Depends(public_rate_limiter)],
)
async def list_org_settings_public(
    service: Annotated[OrgSettingsService, Depends()],
) -> list[OrgSettingsPublicResponse]:
    return await service.list_all()


@router.get("", response_model=OrgSettingsResponse)
async def get_org_settings(
    service: Annotated[OrgSettingsService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
) -> OrgSettingsResponse:
    return await service.get_by_enterprise_id(current_user.enterprise_id)


@router.patch("", response_model=OrgSettingsResponse)
async def update_org_settings(
    patch: OrgSettingsPatch,
    service: Annotated[OrgSettingsService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_admin)],
) -> OrgSettingsResponse:
    return await service.update_settings(current_user.enterprise_id, patch)


@router.get("/usage", response_model=UsageSummaryResponse)
async def get_usage_summary(
    service: Annotated[OrgSettingsService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
) -> UsageSummaryResponse:
    return await service.get_usage_summary(current_user.enterprise_id)


@router.put("/api-key", response_model=OrgSettingsResponse)
async def set_openai_api_key(
    patch: OrgSettingsApiKeyPatch,
    service: Annotated[OrgSettingsService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_admin)],
) -> OrgSettingsResponse:
    return await service.set_openai_key(
        current_user.enterprise_id, patch.encrypted_openai_api_key
    )


@router.delete("/api-key", response_model=OrgSettingsResponse)
async def delete_openai_api_key(
    service: Annotated[OrgSettingsService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_admin)],
) -> OrgSettingsResponse:
    return await service.delete_openai_key(current_user.enterprise_id)


@router.put("/widget-origins", response_model=OrgSettingsResponse)
async def set_widget_origins(
    request: WidgetOriginsRequest,
    service: Annotated[OrgSettingsService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_admin)],
) -> OrgSettingsResponse:
    return await service.set_widget_origins(current_user.enterprise_id, request)
