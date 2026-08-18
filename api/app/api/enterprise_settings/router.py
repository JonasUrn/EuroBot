from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.auth.dependencies import require_admin, require_employee
from app.api.enterprise_settings.models import (
    OrgSettingsPatch,
    OrgSettingsPublicResponse,
    OrgSettingsResponse,
    PrivacyPostureResponse,
    UsageSummaryResponse,
    WidgetOriginsRequest,
)
from app.api.enterprise_settings.service import OrgSettingsService
from app.api.infrastructure.rate_limit import public_rate_limiter
from app.api.user.models import UserResponse
from app.config import config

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


@router.get("/privacy-posture", response_model=PrivacyPostureResponse)
async def get_privacy_posture(
    current_user: Annotated[UserResponse, Depends(require_employee)],
) -> PrivacyPostureResponse:
    """
    Retention windows and processing facts, read from live config.

    Served from configuration rather than written into the UI so the numbers a
    customer copies into their own privacy policy cannot drift from the TTL
    indexes that actually enforce them.
    """
    _ = current_user
    return PrivacyPostureResponse(
        policy_version=config["privacy_policy_version"],
        retention_messages_days=config["retention_messages_days"],
        retention_conversations_days=config["retention_conversations_days"],
        retention_notifications_days=config["retention_notifications_days"],
        retention_pii_token_map_hours=config["retention_pii_token_map_hours"],
        pii_masking_enabled=config["pii_masking_enabled"],
        model_provider=config["model_provider"],
        embedding_provider=config["embedding_provider"],
        ai_marking_method="metadata",
    )


@router.get("/usage", response_model=UsageSummaryResponse)
async def get_usage_summary(
    service: Annotated[OrgSettingsService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
) -> UsageSummaryResponse:
    return await service.get_usage_summary(current_user.enterprise_id)


@router.put("/widget-origins", response_model=OrgSettingsResponse)
async def set_widget_origins(
    request: WidgetOriginsRequest,
    service: Annotated[OrgSettingsService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_admin)],
) -> OrgSettingsResponse:
    return await service.set_widget_origins(current_user.enterprise_id, request)
