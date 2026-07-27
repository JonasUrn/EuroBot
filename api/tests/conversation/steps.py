from datetime import UTC, datetime

from app.api.conversation.chat_message_models import AssistantResponseType, MessageRole
from app.api.conversation.conversation_models import ConversationStatus


class ConversationDataBuilder:
    def __init__(self):
        self._data = {
            "user_id": "test_user_id",
            "enterprise_id": "test_enterprise_id",
            "title": None,
            "status": ConversationStatus.BOT.value,
            "created_at": datetime.now(UTC),
            "updated_at": datetime.now(UTC),
            "last_user_message_at": None,
        }

    def with_user_id(self, user_id: str):
        self._data["user_id"] = user_id
        return self

    def with_enterprise_id(self, enterprise_id: str):
        self._data["enterprise_id"] = enterprise_id
        return self

    def with_title(self, title: str):
        self._data["title"] = title
        return self

    def with_status(self, status: ConversationStatus):
        self._data["status"] = status.value
        return self

    def with_updated_at(self, updated_at: datetime):
        self._data["updated_at"] = updated_at
        return self

    def with_last_user_message_at(self, last_user_message_at: datetime):
        self._data["last_user_message_at"] = last_user_message_at
        return self

    def with_assigned_employee_id(self, employee_id: str | None):
        self._data["assigned_employee_id"] = employee_id
        return self

    def build(self) -> dict:
        return self._data.copy()


class ChatMessageDataBuilder:
    def __init__(self):
        self._data = {
            "conversation_id": "test_conversation_id",
            "enterprise_id": "test_enterprise_id",
            "role": MessageRole.USER.value,
            "content": "Test message content",
            "response_type": None,
            "total_tokens": None,
            "created_at": datetime.now(UTC),
        }

    def with_conversation_id(self, conversation_id: str):
        self._data["conversation_id"] = conversation_id
        return self

    def with_enterprise_id(self, enterprise_id: str):
        self._data["enterprise_id"] = enterprise_id
        return self

    def with_role(self, role: MessageRole):
        self._data["role"] = role.value
        return self

    def with_content(self, content: str):
        self._data["content"] = content
        return self

    def with_response_type(self, response_type: AssistantResponseType):
        self._data["response_type"] = response_type.value
        return self

    def with_total_tokens(self, total_tokens: int):
        self._data["total_tokens"] = total_tokens
        return self

    def build(self) -> dict:
        return self._data.copy()


class ChatMessageCreateBuilder:
    def __init__(self):
        self._data = {
            "content": "Test message content",
        }

    def with_content(self, content: str):
        self._data["content"] = content
        return self

    def build(self) -> dict:
        return self._data.copy()
