from datetime import UTC, datetime


class EnterpriseDataBuilder:
    """Builder for Enterprise repository data objects"""

    def __init__(self):
        self._data = {
            "name": "Test Enterprise",
            "email": "enterprise@example.com",
            "owner_id": "",
            "created_at": datetime.now(UTC),
        }

    def with_name(self, name: str):
        self._data["name"] = name
        return self

    def with_email(self, email: str):
        self._data["email"] = email
        return self

    def with_owner_id(self, owner_id: str):
        self._data["owner_id"] = owner_id
        return self

    def build(self) -> dict:
        return self._data.copy()


class EnterpriseCreateBuilder:
    """Builder for Enterprise creation requests (API layer)"""

    def __init__(self):
        self._data = {
            "name": "Test Enterprise",
            "email": "enterprise@example.com",
            "password": "testpassword123",
            "privacy_accepted": True,
        }

    def with_name(self, name: str):
        self._data["name"] = name
        return self

    def with_email(self, email: str):
        self._data["email"] = email
        return self

    def with_password(self, password: str):
        self._data["password"] = password
        return self

    def with_privacy_accepted(self, privacy_accepted: bool):
        self._data["privacy_accepted"] = privacy_accepted
        return self

    def build(self) -> dict:
        return self._data.copy()
