import base64
from datetime import UTC, datetime
from io import BytesIO


class DocumentDataBuilder:
    def __init__(self):
        self._data = {
            "enterprise_id": "test_enterprise_id",
            "enterprise_level": True,
            "project": "test project",
            "user_id": "test_user_id",
            "filename": "test_document.txt",
            "content_type": "text/plain",
            "file_data": base64.b64encode(b"Test content").decode("utf-8"),
            "text_content": "Test content",
            "file_size": 12,
            "uploaded_at": datetime.now(UTC),
        }

    def with_enterprise_id(self, enterprise_id: str):
        self._data["enterprise_id"] = enterprise_id
        return self

    def with_user_id(self, user_id: str):
        self._data["user_id"] = user_id
        return self

    def with_filename(self, filename: str):
        self._data["filename"] = filename
        return self

    def with_content_type(self, content_type: str):
        self._data["content_type"] = content_type
        return self

    def with_text_content(self, text_content: str):
        self._data["text_content"] = text_content
        self._data["file_data"] = base64.b64encode(text_content.encode()).decode(
            "utf-8"
        )
        self._data["file_size"] = len(text_content.encode())
        return self

    def with_project(self, project: str):
        self._data["project"] = project
        return self

    def build(self) -> dict:
        return self._data.copy()


def create_test_file(
    content: bytes, filename: str, content_type: str
) -> tuple[BytesIO, str, str]:
    return BytesIO(content), filename, content_type


class ChunkDataBuilder:
    def __init__(self):
        self._data = {
            "document_id": "test_document_id",
            "enterprise_id": "test_enterprise_id",
            "org_id": "test_enterprise_id",
            "enterprise_level": True,
            "project": "test project",
            "user_id": "test_user_id",
            "filename": "test_document.txt",
            "content_type": "text/plain",
            "chunk_index": 0,
            "text": "Test chunk content",
            "metadata": {
                "document_id": "test_document_id",
                "enterprise_id": "test_enterprise_id",
                "org_id": "test_enterprise_id",
                "project": "test project",
                "user_id": "test_user_id",
                "filename": "test_document.txt",
                "content_type": "text/plain",
                "chunk_index": 0,
            },
            "created_at": datetime.now(UTC),
        }

    def with_document_id(self, document_id: str):
        self._data["document_id"] = document_id
        self._data["metadata"]["document_id"] = document_id
        return self

    def with_enterprise_id(self, enterprise_id: str):
        self._data["enterprise_id"] = enterprise_id
        self._data["org_id"] = enterprise_id
        self._data["metadata"]["enterprise_id"] = enterprise_id
        self._data["metadata"]["org_id"] = enterprise_id
        return self

    def with_project(self, project: str):
        self._data["project"] = project
        self._data["metadata"]["project"] = project
        return self

    def with_chunk_index(self, index: int):
        self._data["chunk_index"] = index
        self._data["metadata"]["chunk_index"] = index
        return self

    def with_text(self, text: str):
        self._data["text"] = text
        return self

    def build(self) -> dict:
        return self._data.copy()
