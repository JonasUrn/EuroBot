from datetime import UTC, datetime

from app.api.user.models import UserRole


class UserDataBuilder:
    """Builder for User repository data objects"""

    def __init__(self):
        self._data = {
            "email": "test@example.com",
            "role": UserRole.USER.value,
            "enterprise_id": "test_enterprise_id",
            "password_hash": "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.G5HhGwPwQ3Kkxa",
            "created_at": datetime.now(UTC),
            "updated_at": datetime.now(UTC),
        }

    def with_email(self, email: str):
        self._data["email"] = email
        return self

    def with_role(self, role: UserRole):
        self._data["role"] = role.value
        return self

    def with_enterprise_id(self, enterprise_id: str):
        self._data["enterprise_id"] = enterprise_id
        return self

    def with_password_hash(self, password_hash: str):
        self._data["password_hash"] = password_hash
        return self

    def build(self) -> dict:
        return self._data.copy()


class UserCreateBuilder:
    """Builder for User creation requests (API layer)"""

    def __init__(self):
        self._data = {
            "email": "test@example.com",
            "role": "user",
            "enterprise_id": "test_enterprise_id",
        }

    def with_email(self, email: str):
        self._data["email"] = email
        return self

    def with_role(self, role: str):
        self._data["role"] = role
        return self

    def with_enterprise_id(self, enterprise_id: str):
        self._data["enterprise_id"] = enterprise_id
        return self

    def build(self) -> dict:
        return self._data.copy()
