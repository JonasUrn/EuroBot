from datetime import datetime

from pydantic import BaseModel, EmailStr


class EnterpriseCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    privacy_accepted: bool = False


class EnterpriseResponse(BaseModel):
    id: str
    name: str
    owner_id: str
    email: str
    created_at: datetime
    privacy_accepted_at: datetime | None = None
    privacy_version: str | None = None
