class OrgSettingsDataBuilder:
    """Builder for OrgSettings repository data objects"""

    def __init__(self):
        self._data = {
            "enterprise_id": "test_enterprise_id",
            "title": "Test Organization",
            "default_language": "english",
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

    def build(self) -> dict:
        return self._data.copy()
