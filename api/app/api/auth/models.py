from pydantic import BaseModel, EmailStr, Field

from app.api.enterprise_settings.models import PlanType
from app.api.user.models import UserRole


class RegisterRequest(BaseModel):
    company_name: str
    admin_email: EmailStr
    admin_password: str = Field(min_length=8)
    plan_type: PlanType = PlanType.TRIAL
    encrypted_openai_api_key: str | None = None
    privacy_accepted: bool
    signup_code: str = Field(min_length=1)


class CustomerRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    privacy_accepted: bool


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class PasswordChangeRequest(BaseModel):
    token: str
    password: str = Field(min_length=8)
    privacy_accepted: bool = False


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AnonymousAuthRequest(BaseModel):
    enterprise_id: str


class TokenPayload(BaseModel):
    sub: str
    email: str | None
    role: UserRole
    enterprise_id: str | None
    exp: int
    iat: int
