from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query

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
from app.api.audit.models import (
    PLATFORM_CHAIN_ID,
    AuditAction,
    AuditActorType,
    AuditChainVerification,
    AuditLogPage,
    AuditRecordResponse,
    AuditResourceType,
    AuditStatus,
    platform_actor_id,
)
from app.api.audit.service import AuditService
from app.api.infrastructure.rate_limit import admin_login_rate_limiter
from app.api.security.models import AlertingStatus, AlertTestResult
from app.api.security.service import SecurityIncidentService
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
    audit: Annotated[AuditService, Depends()],
) -> AdminTokenResponse:
    # Audited here rather than in AdminAuthService: that service is synchronous
    # and constructed without DI, and platform-admin logins are the highest-value
    # signal for Epic E's failed-auth detection, so they must be recorded.
    actor_id = platform_actor_id(request.email)
    try:
        response = auth_service.login(email=request.email, password=request.password)
    except Exception:
        await audit.record_safe(
            action=AuditAction.AUTH_ADMIN_LOGIN,
            resource_type=AuditResourceType.USER,
            actor_id=actor_id,
            actor_type=AuditActorType.PLATFORM_ADMIN,
            status=AuditStatus.FAILURE,
        )
        raise
    await audit.record_safe(
        action=AuditAction.AUTH_ADMIN_LOGIN,
        resource_type=AuditResourceType.USER,
        actor_id=actor_id,
        actor_type=AuditActorType.PLATFORM_ADMIN,
        status=AuditStatus.SUCCESS,
    )
    return response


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
)
async def delete_enterprise(
    enterprise_id: str,
    service: Annotated[EnterpriseAdminService, Depends()],
    admin: Annotated[AdminTokenPayload, Depends(require_platform_admin)],
) -> CascadeDeleteResponse:
    return await service.cascade_delete(
        enterprise_id, actor_id=platform_actor_id(admin.sub)
    )


@router.get("/audit-log", response_model=AuditLogPage)
async def list_admin_audit_log(
    audit: Annotated[AuditService, Depends()],
    admin: Annotated[AdminTokenPayload, Depends(require_platform_admin)],
    chain_id: str | None = None,
    enterprise_id: str | None = None,
    action: AuditAction | None = None,
    resource_type: AuditResourceType | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    before_seq: int | None = Query(default=None, ge=1),
) -> AuditLogPage:
    # Platform admins read across tenants, including the PLATFORM_CHAIN_ID chain
    # that holds admin actions and pre-auth login failures.
    records = await audit.list_records(
        chain_id=chain_id,
        enterprise_id=enterprise_id,
        action=action,
        resource_type=resource_type,
        start=start,
        end=end,
        limit=limit,
        before_seq=before_seq,
    )
    items = [AuditRecordResponse(**record) for record in records]
    return AuditLogPage(
        items=items,
        next_cursor=items[-1].seq if len(items) == limit else None,
    )


@router.get("/audit-log/verify", response_model=AuditChainVerification)
async def verify_admin_audit_log(
    audit: Annotated[AuditService, Depends()],
    admin: Annotated[AdminTokenPayload, Depends(require_platform_admin)],
    chain_id: str = PLATFORM_CHAIN_ID,
) -> AuditChainVerification:
    return await audit.verify_chain(chain_id)


@router.get(
    "/security/alerting",
    response_model=AlertingStatus,
    dependencies=[Depends(require_platform_admin)],
)
async def get_alerting_status(
    service: Annotated[SecurityIncidentService, Depends()],
) -> AlertingStatus:
    """
    Whether Task E1's breach alerts can reach a human, plus the active
    thresholds.

    Platform-admin rather than tenant-owner because the webhook is a
    deployment-level setting that alerts the EuroBot operations team. A tenant
    owner can see their own incidents but has no way to act on this, so showing
    it to them would be instructions they cannot follow.
    """
    return service.alerting_status()


@router.post(
    "/security/alerting/test",
    response_model=AlertTestResult,
    dependencies=[Depends(require_platform_admin)],
)
async def send_test_alert(
    service: Annotated[SecurityIncidentService, Depends()],
) -> AlertTestResult:
    """
    Post a harmless message to the configured channel.

    The setup page needs a way to prove the webhook works; the alternative is
    trusting a pasted URL, or staging a real attack to find out. Creates no
    incident record -- nothing has happened.
    """
    delivered = await service.send_test_alert()
    return AlertTestResult(
        delivered=delivered,
        detail=(
            "Test alert delivered. Check the channel."
            if delivered
            else "Not delivered. SECURITY_ALERT_WEBHOOK_URL is unset, or the "
            "webhook rejected the request."
        ),
    )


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
