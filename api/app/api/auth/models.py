from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.api.user.models import UserRole


class RegisterRequest(BaseModel):
    company_name: str
    admin_email: EmailStr
    admin_password: str = Field(min_length=8)
    privacy_accepted: bool
    # Enforced by AuthService, not by the schema, because REQUIRE_SIGNUP_CODE
    # can switch the gate off for local development.
    signup_code: str | None = None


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


class BrowserSessionResumeRequest(BaseModel):
    enterprise_id: str
    browser_token: str = Field(min_length=32, max_length=256)


class BrowserSessionRevokeRequest(BaseModel):
    browser_token: str = Field(min_length=32, max_length=256)


class BrowserSessionResponse(BaseModel):
    browser_token: str
    expires_at: datetime


class BrowserSessionResumeResponse(BrowserSessionResponse, TokenResponse):
    pass


class TokenPayload(BaseModel):
    sub: str
    email: str | None
    role: UserRole
    enterprise_id: str | None
    exp: int
    iat: int
