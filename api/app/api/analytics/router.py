from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.analytics.models import (
    AnalyticsSummaryResponse,
    DailyCount,
    EmployeeDetailResponse,
    EmployeeSummary,
)
from app.api.analytics.repository import AnalyticsRepository
from app.api.audit.models import AuditResourceType
from app.api.audit.service import AuditService
from app.api.auth.dependencies import require_employee, verify_enterprise_access
from app.api.user.models import UserResponse
from app.api.user.service import UserService

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary", response_model=AnalyticsSummaryResponse)
async def get_analytics_summary(
    repo: Annotated[AnalyticsRepository, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
    days: int = Query(default=30, ge=1, le=365),
) -> AnalyticsSummaryResponse:
    data = await repo.get_summary(current_user.enterprise_id, days)

    by_day = [
        DailyCount(date=d["_id"], count=d["count"]) for d in data.get("by_day", [])
    ]
    employees = [
        EmployeeSummary(
            employee_id=e["_id"]["employee_id"],
            employee_email=e["_id"]["employee_email"] or "",
            total=e["count"],
        )
        for e in data.get("by_employee", [])
    ]
    total_closed = sum(d.count for d in by_day)
    avg_per_day = round(total_closed / days, 2)

    return AnalyticsSummaryResponse(
        total_closed=total_closed,
        avg_per_day=avg_per_day,
        tickets_by_day=by_day,
        employees=employees,
    )


@router.get("/employee/{employee_id}", response_model=EmployeeDetailResponse)
async def get_employee_analytics(
    employee_id: str,
    repo: Annotated[AnalyticsRepository, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
    user_service: Annotated[UserService, Depends()],
    audit: Annotated[AuditService, Depends()],
    days: int = Query(default=30, ge=1, le=365),
) -> EmployeeDetailResponse:
    employee = await user_service.get_by_id(employee_id)
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    # Answers 404 rather than 403 so an id that belongs to another tenant is
    # indistinguishable from one that does not exist. The refusal is still
    # audited as a cross-tenant attempt.
    await verify_enterprise_access(
        resource_enterprise_id=employee.enterprise_id,
        current_user=current_user,
        audit=audit,
        resource_type=AuditResourceType.USER,
        resource_id=employee_id,
        status_code=404,
        detail="Employee not found",
    )

    by_day = await repo.get_employee_detail(
        current_user.enterprise_id, employee_id, days
    )

    tickets_by_day = [DailyCount(date=d["date"], count=d["count"]) for d in by_day]
    total = sum(d.count for d in tickets_by_day)

    return EmployeeDetailResponse(
        employee_id=employee_id,
        employee_email=employee.email or "",
        total=total,
        tickets_by_day=tickets_by_day,
    )
