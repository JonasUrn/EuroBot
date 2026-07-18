from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.auth.dependencies import require_employee
from app.api.notifications.models import NotificationListResponse
from app.api.notifications.service import NotificationService
from app.api.user.models import UserResponse

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=NotificationListResponse)
async def list_notifications(
    service: Annotated[NotificationService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> NotificationListResponse:
    return await service.list_for_user(
        user_id=current_user.id,
        page=page,
        page_size=page_size,
    )


@router.post("/read-all", status_code=204)
async def mark_all_read(
    service: Annotated[NotificationService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
) -> None:
    await service.mark_all_read(current_user.id)


@router.delete("", status_code=204)
async def clear_all_notifications(
    service: Annotated[NotificationService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
) -> None:
    await service.clear_all(current_user.id)
