from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, EmailStr


class UserRole(StrEnum):
    ANONYMOUS = "anonymous"
    USER = "user"
    EMPLOYEE = "employee"
    ADMIN = "admin"
    OWNER = "owner"


class UserStatus(StrEnum):
    PENDING = "pending"
    ACTIVE = "active"


class UserCreate(BaseModel):
    email: EmailStr | None = None
    role: UserRole
    enterprise_id: str | None = None
    password: str | None = None
    status: UserStatus = UserStatus.ACTIVE
    privacy_accepted: bool = False


class UserInviteCreate(BaseModel):
    email: EmailStr
    role: UserRole
    enterprise_id: str


class UserResponse(BaseModel):
    id: str
    email: str | None
    role: UserRole
    status: UserStatus
    enterprise_id: str | None
    created_at: datetime
    updated_at: datetime
    privacy_accepted_at: datetime | None = None
    privacy_version: str | None = None
