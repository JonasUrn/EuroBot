from datetime import UTC, datetime


class ConversationKnowledgeDataBuilder:
    def __init__(self):
        self._data = {
            "enterprise_id": "test_enterprise_id",
            "conversation_id": "test_conversation_id",
            "summary_markdown": "## Question\nWhat is the return policy?\n\n## Answer\nItems can be returned within 30 days.",
            "created_by_id": "test_user_id",
            "created_by_email": "test@example.com",
            "created_at": datetime.now(UTC),
        }

    def with_enterprise_id(self, enterprise_id: str):
        self._data["enterprise_id"] = enterprise_id
        return self

    def with_conversation_id(self, conversation_id: str):
        self._data["conversation_id"] = conversation_id
        return self

    def with_summary_markdown(self, summary_markdown: str):
        self._data["summary_markdown"] = summary_markdown
        return self

    def with_created_by_id(self, created_by_id: str):
        self._data["created_by_id"] = created_by_id
        return self

    def with_created_by_email(self, created_by_email: str):
        self._data["created_by_email"] = created_by_email
        return self

    def build(self) -> dict:
        return self._data.copy()
