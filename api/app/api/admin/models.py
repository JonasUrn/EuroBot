from datetime import datetime

from pydantic import BaseModel, EmailStr

from app.api.enterprise_settings.models import PlanType


class AdminLoginRequest(BaseModel):
    email: EmailStr
    password: str


class AdminTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AdminTokenPayload(BaseModel):
    sub: str
    is_platform_admin: bool
    exp: int
    iat: int


class EnterpriseSummary(BaseModel):
    id: str
    name: str
    email: str
    owner_email: str | None
    plan_type: PlanType
    created_at: datetime
    user_count: int
    conversation_count: int
    document_count: int
    storage_used_bytes: int
    usage_embedding_cost: float
    usage_reply_cost: float
    has_openai_key: bool


class EnterpriseDetail(EnterpriseSummary):
    privacy_accepted_at: datetime | None
    privacy_version: str | None


class CascadeDeleteResponse(BaseModel):
    enterprise_id: str
    deleted: dict[str, int]
    already_deleted: bool = False
