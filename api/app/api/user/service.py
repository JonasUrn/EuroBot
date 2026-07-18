from datetime import UTC, datetime
from typing import Annotated

import bcrypt
from fastapi import Depends, HTTPException

from app.api.user.models import UserCreate, UserResponse, UserRole, UserStatus
from app.api.user.repository import UserRepository
from app.config import config


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode()[:72], hashed.encode())


class UserService:
    def __init__(self, repository: Annotated[UserRepository, Depends()]):
        self.repository = repository

    async def create(self, user_data: UserCreate) -> UserResponse:
        if (
            user_data.status == UserStatus.ACTIVE
            and not user_data.password
            and user_data.role != UserRole.ANONYMOUS
        ):
            raise HTTPException(status_code=400, detail="Password is required")
        now = datetime.now(UTC)
        user_dict = {
            "email": user_data.email,
            "role": user_data.role.value,
            "status": user_data.status.value,
            "enterprise_id": user_data.enterprise_id,
            "password_hash": (
                hash_password(user_data.password) if user_data.password else None
            ),
            "privacy_accepted_at": now if user_data.privacy_accepted else None,
            "privacy_version": (
                config["privacy_policy_version"] if user_data.privacy_accepted else None
            ),
            "created_at": now,
            "updated_at": now,
        }
        result = await self.repository.create(user_dict)
        return self._to_response(result)

    async def create_owner(
        self,
        email: str,
        password: str,
        enterprise_id: str,
        privacy_accepted: bool = False,
    ) -> UserResponse:
        now = datetime.now(UTC)
        user_dict = {
            "email": email,
            "role": UserRole.OWNER.value,
            "status": UserStatus.ACTIVE.value,
            "enterprise_id": enterprise_id,
            "password_hash": hash_password(password),
            "privacy_accepted_at": now if privacy_accepted else None,
            "privacy_version": (
                config["privacy_policy_version"] if privacy_accepted else None
            ),
            "created_at": now,
            "updated_at": now,
        }
        result = await self.repository.create(user_dict)
        return self._to_response(result)

    async def get_by_id(self, user_id: str) -> UserResponse | None:
        result = await self.repository.get_by_id(user_id)
        if result:
            return self._to_response(result)
        return None

    async def get_by_email(self, email: str | None) -> UserResponse | None:
        if not email:
            return None
        result = await self.repository.get_by_email(email)
        if result:
            return self._to_response(result)
        return None

    async def delete(self, user_id: str) -> bool:
        return await self.repository.delete(user_id)

    async def get_by_enterprise_id(self, enterprise_id: str) -> list[UserResponse]:
        results = await self.repository.get_by_enterprise_id(enterprise_id)
        return [self._to_response(r) for r in results]

    async def set_password_and_activate(
        self, user_id: str, password: str, privacy_accepted: bool = False
    ) -> UserResponse:
        now = datetime.now(UTC)
        updated = await self.repository.update_user_credentials(
            user_id=user_id,
            password_hash=hash_password(password),
            status=UserStatus.ACTIVE.value,
            privacy_accepted_at=now if privacy_accepted else None,
            privacy_version=(
                config["privacy_policy_version"] if privacy_accepted else None
            ),
            updated_at=now,
        )
        if not updated:
            raise HTTPException(status_code=404, detail="User not found")
        return self._to_response(updated)

    async def update_password(self, user_id: str, password: str) -> UserResponse:
        updated = await self.repository.update_user_credentials(
            user_id=user_id,
            password_hash=hash_password(password),
            updated_at=datetime.now(UTC),
        )
        if not updated:
            raise HTTPException(status_code=404, detail="User not found")
        return self._to_response(updated)

    def _to_response(self, data: dict) -> UserResponse:
        return UserResponse(
            id=data["id"],
            email=data.get("email"),
            role=UserRole(data["role"]),
            status=UserStatus(data.get("status", UserStatus.ACTIVE.value)),
            enterprise_id=data["enterprise_id"],
            created_at=data["created_at"],
            updated_at=data["updated_at"],
            privacy_accepted_at=data.get("privacy_accepted_at"),
            privacy_version=data.get("privacy_version"),
        )
