from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.auth.models import (
    AnonymousAuthRequest,
    CustomerRegisterRequest,
    ForgotPasswordRequest,
    LoginRequest,
    PasswordChangeRequest,
    RegisterRequest,
    TokenResponse,
)
from app.api.auth.service import AuthService
from app.api.infrastructure.rate_limit import (
    anonymous_rate_limiter,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/anonymous", response_model=TokenResponse)
async def create_anonymous_user(
    request: AnonymousAuthRequest,
    service: Annotated[AuthService, Depends()],
    _: None = Depends(anonymous_rate_limiter),
) -> TokenResponse:
    return await service.create_anonymous_user(request.enterprise_id)


@router.post("/register", response_model=TokenResponse)
async def register(
    request: RegisterRequest, service: Annotated[AuthService, Depends()]
) -> TokenResponse:
    return await service.register(
        company_name=request.company_name,
        admin_email=request.admin_email,
        admin_password=request.admin_password,
        plan_type=request.plan_type,
        encrypted_openai_api_key=request.encrypted_openai_api_key,
        privacy_accepted=request.privacy_accepted,
        signup_code=request.signup_code,
    )


@router.post("/register/customer", response_model=TokenResponse)
async def register_customer(
    request: CustomerRegisterRequest,
    service: Annotated[AuthService, Depends()],
) -> TokenResponse:
    return await service.register_customer(
        email=request.email,
        password=request.password,
        privacy_accepted=request.privacy_accepted,
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    request: LoginRequest, service: Annotated[AuthService, Depends()]
) -> TokenResponse:
    return await service.login(
        email=request.email,
        password=request.password,
    )


@router.post("/forgot-password", status_code=204)
async def forgot_password(
    request: ForgotPasswordRequest, service: Annotated[AuthService, Depends()]
) -> None:
    await service.forgot_password(request.email)


@router.post("/reset-password", status_code=204)
async def reset_password(
    request: PasswordChangeRequest, service: Annotated[AuthService, Depends()]
) -> None:
    await service.reset_password(request.token, request.password)


@router.post("/accept-invite", status_code=204)
async def accept_invite(
    request: PasswordChangeRequest, service: Annotated[AuthService, Depends()]
) -> None:
    await service.accept_invite(
        request.token, request.password, request.privacy_accepted
    )
