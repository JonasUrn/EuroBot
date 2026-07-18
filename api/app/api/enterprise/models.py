from datetime import datetime

from pydantic import BaseModel, EmailStr

from app.api.enterprise_settings.models import PlanType


class EnterpriseCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    plan_type: PlanType = PlanType.TRIAL
    encrypted_openai_api_key: str | None = None
    privacy_accepted: bool = False


class EnterpriseResponse(BaseModel):
    id: str
    name: str
    owner_id: str
    email: str
    created_at: datetime
    privacy_accepted_at: datetime | None = None
    privacy_version: str | None = None
