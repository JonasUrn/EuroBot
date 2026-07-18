from datetime import datetime

from pydantic import BaseModel, Field


class SignupCodeCreate(BaseModel):
    notes: str | None = Field(default=None, max_length=500)
    max_active_companies_override: bool = True


class SignupCodeResponse(BaseModel):
    id: str
    code_prefix: str
    created_at: datetime
    created_by_email: str
    expires_at: datetime
    used_at: datetime | None
    used_for_enterprise_id: str | None
    used_for_email: str | None
    notes: str | None
    max_active_companies_override: bool


class SignupCodeWithRawResponse(SignupCodeResponse):
    code: str
