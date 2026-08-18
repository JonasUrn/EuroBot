from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.api.auth.dependencies import require_authenticated
from app.api.consent.models import ConsentCreate, ConsentResponse, ConsentType
from app.api.consent.service import ConsentService
from app.api.user.models import UserResponse

router = APIRouter(prefix="/consent", tags=["consent"])


@router.get("", response_model=list[ConsentResponse])
async def list_my_consents(
    service: Annotated[ConsentService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_authenticated)],
) -> list[ConsentResponse]:
    return await service.list_for_user(current_user.id)


@router.post("", response_model=ConsentResponse, status_code=201)
async def give_consent(
    data: ConsentCreate,
    service: Annotated[ConsentService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_authenticated)],
) -> ConsentResponse:
    if not current_user.enterprise_id:
        raise HTTPException(
            status_code=422, detail="enterprise_id is required to record consent"
        )
    return await service.give(
        user_id=current_user.id,
        enterprise_id=current_user.enterprise_id,
        user_role=str(current_user.role),
        consent_type=data.consent_type,
    )


@router.delete("/{consent_type}", status_code=204)
async def withdraw_consent(
    consent_type: ConsentType,
    service: Annotated[ConsentService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_authenticated)],
) -> None:
    # Withdrawal is idempotent on purpose: a user who withdraws twice, or whose
    # first attempt failed client-side, should not get an error telling them
    # their data is still being processed when it is not.
    await service.withdraw(
        user_id=current_user.id,
        enterprise_id=current_user.enterprise_id or "",
        user_role=str(current_user.role),
        consent_type=consent_type,
    )
