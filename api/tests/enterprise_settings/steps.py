class OrgSettingsDataBuilder:
    """Builder for OrgSettings repository data objects"""

    def __init__(self):
        self._data = {
            "enterprise_id": "test_enterprise_id",
            "title": "Test Organization",
            "default_language": "en",
            "enabled_languages": ["en"],
            "allow_anonymous_reference_docs": False,
            "allow_logged_in_reference_docs": False,
            "allow_reference_highlights": False,
        }

    def with_enterprise_id(self, enterprise_id: str):
        self._data["enterprise_id"] = enterprise_id
        return self

    def with_title(self, title: str):
        self._data["title"] = title
        return self

    def with_default_language(self, default_language: str):
        self._data["default_language"] = default_language
        return self

    def with_enabled_languages(self, enabled_languages: list[str]):
        self._data["enabled_languages"] = list(enabled_languages)
        return self

    def with_escalation_mode(self, escalation_mode: str):
        self._data["escalation_mode"] = escalation_mode
        return self

    def with_fallback_messages(self, fallback_messages: dict[str, str]):
        self._data["fallback_messages"] = dict(fallback_messages)
        return self

    def build(self) -> dict:
        return self._data.copy()
