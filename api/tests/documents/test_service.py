import base64
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException, UploadFile
from hamcrest import (
    assert_that,
    contains_string,
    equal_to,
    greater_than,
    has_length,
    is_,
    is_not,
    none,
)

from app.api.documents.service import DocumentService
from app.api.enterprise_settings.models import PlanType


def _make_org_settings_service() -> MagicMock:
    mock_org_settings_service = MagicMock()
    mock_org_settings_service.ensure_can_embed = AsyncMock(return_value=None)
    mock_org_settings_service.ensure_storage_available = AsyncMock(return_value=None)
    mock_org_settings_service.get_usage_summary = AsyncMock(
        return_value=SimpleNamespace(plan_type=PlanType.TRIAL)
    )
    mock_org_settings_service.get_decrypted_openai_key = AsyncMock(return_value=None)
    mock_org_settings_service.add_usage_cost = AsyncMock(return_value=None)
    mock_org_settings_service.add_storage_usage = AsyncMock(return_value=None)
    return mock_org_settings_service


def _make_document_service(
    mock_repo: MagicMock,
    mock_chunk_repo: MagicMock,
    mock_vector_store: MagicMock,
) -> DocumentService:
    return DocumentService(
        mock_repo,
        mock_chunk_repo,
        mock_vector_store,
        _make_org_settings_service(),
    )


class TestDocumentService:
    @pytest.mark.asyncio
    async def test_given_valid_txt_file_when_uploading_then_extracts_text_content(self):
        mock_repo = MagicMock()
        mock_repo.create = AsyncMock(
            return_value={
                "id": "doc_id",
                "enterprise_id": "enterprise_123",
                "enterprise_level": True,
                "project": "test project",
                "user_id": "user_123",
                "filename": "test.txt",
                "content_type": "text/plain",
                "file_data": base64.b64encode(b"Hello World").decode("utf-8"),
                "text_content": "Hello World",
                "file_size": 11,
                "uploaded_at": datetime.now(UTC),
            }
        )
        mock_chunk_repo = MagicMock()
        mock_chunk_repo.create_many = AsyncMock(return_value=0)

        mock_vector_store = MagicMock()
        mock_vector_store.aadd_documents = AsyncMock(return_value=None)
        mock_vector_store._collection = MagicMock()
        mock_vector_store._collection.delete_many = AsyncMock(
            return_value=MagicMock(deleted_count=0)
        )

        service = _make_document_service(mock_repo, mock_chunk_repo, mock_vector_store)

        mock_file = MagicMock(spec=UploadFile)
        mock_file.filename = "test.txt"
        mock_file.content_type = "text/plain"
        mock_file.read = AsyncMock(return_value=b"Hello World")

        result = await service.upload(
            file=mock_file, enterprise_id="enterprise_123", user_id="user_123"
        )

        assert_that(result.filename, equal_to("test.txt"))
        create_call_args = mock_repo.create.call_args[0][0]
        assert_that(create_call_args["text_content"], equal_to("Hello World"))

    @pytest.mark.asyncio
    async def test_given_unsupported_file_type_when_uploading_then_raises_400(self):
        mock_repo = MagicMock()
        mock_chunk_repo = MagicMock()
        mock_vector_store = MagicMock()
        mock_vector_store.aadd_documents = AsyncMock(return_value=None)
        mock_vector_store._collection = MagicMock()
        mock_vector_store._collection.delete_many = AsyncMock(
            return_value=MagicMock(deleted_count=0)
        )

        service = _make_document_service(mock_repo, mock_chunk_repo, mock_vector_store)

        mock_file = MagicMock(spec=UploadFile)
        mock_file.filename = "test.exe"
        mock_file.content_type = "application/octet-stream"

        with pytest.raises(HTTPException) as exc_info:
            await service.upload(
                file=mock_file, enterprise_id="enterprise_123", user_id="user_123"
            )

        assert_that(exc_info.value.status_code, equal_to(400))

    @pytest.mark.asyncio
    async def test_given_file_too_large_when_uploading_then_raises_400(self):
        mock_repo = MagicMock()
        mock_chunk_repo = MagicMock()
        mock_vector_store = MagicMock()
        mock_vector_store.aadd_documents = AsyncMock(return_value=None)
        mock_vector_store._collection = MagicMock()
        mock_vector_store._collection.delete_many = AsyncMock(
            return_value=MagicMock(deleted_count=0)
        )

        service = _make_document_service(mock_repo, mock_chunk_repo, mock_vector_store)

        mock_file = MagicMock(spec=UploadFile)
        mock_file.filename = "large.txt"
        mock_file.content_type = "text/plain"
        mock_file.read = AsyncMock(return_value=b"x" * (11 * 1024 * 1024))

        with pytest.raises(HTTPException) as exc_info:
            await service.upload(
                file=mock_file, enterprise_id="enterprise_123", user_id="user_123"
            )

        assert_that(exc_info.value.status_code, equal_to(400))

    @pytest.mark.asyncio
    async def test_given_existing_document_when_get_by_id_then_returns_view_response(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_id = AsyncMock(
            return_value={
                "id": "doc_id",
                "enterprise_id": "enterprise_123",
                "enterprise_level": True,
                "project": "test project",
                "user_id": "user_123",
                "filename": "test.txt",
                "content_type": "text/plain",
                "file_data": base64.b64encode(b"Content").decode("utf-8"),
                "text_content": "Content",
                "file_size": 7,
                "uploaded_at": datetime.now(UTC),
            }
        )
        mock_chunk_repo = MagicMock()

        mock_vector_store = MagicMock()
        mock_vector_store.aadd_documents = AsyncMock(return_value=None)
        mock_vector_store._collection = MagicMock()
        mock_vector_store._collection.delete_many = AsyncMock(
            return_value=MagicMock(deleted_count=0)
        )

        service = _make_document_service(mock_repo, mock_chunk_repo, mock_vector_store)

        result = await service.get_by_id("doc_id")

        assert_that(result, is_not(none()))
        assert_that(result.text_content, equal_to("Content"))
        assert_that(result.file_data, is_not(none()))

    @pytest.mark.asyncio
    async def test_given_nonexistent_document_when_get_by_id_then_returns_none(self):
        mock_repo = MagicMock()
        mock_repo.get_by_id = AsyncMock(return_value=None)
        mock_chunk_repo = MagicMock()

        mock_vector_store = MagicMock()
        mock_vector_store.aadd_documents = AsyncMock(return_value=None)
        mock_vector_store._collection = MagicMock()
        mock_vector_store._collection.delete_many = AsyncMock(
            return_value=MagicMock(deleted_count=0)
        )

        service = _make_document_service(mock_repo, mock_chunk_repo, mock_vector_store)

        result = await service.get_by_id("nonexistent_id")

        assert_that(result, is_(none()))

    @pytest.mark.asyncio
    async def test_given_existing_document_when_delete_then_returns_true(self):
        mock_repo = MagicMock()
        mock_repo.get_by_id = AsyncMock(
            return_value={
                "id": "doc_id",
                "enterprise_id": "enterprise_123",
                "file_size": 0,
            }
        )
        mock_repo.delete = AsyncMock(return_value=True)
        mock_chunk_repo = MagicMock()
        mock_chunk_repo.delete_by_document_id = AsyncMock(return_value=2)

        mock_vector_store = MagicMock()
        mock_vector_store.aadd_documents = AsyncMock(return_value=None)
        mock_vector_store._collection = MagicMock()
        mock_vector_store._collection.delete_many = AsyncMock(
            return_value=MagicMock(deleted_count=0)
        )

        service = _make_document_service(mock_repo, mock_chunk_repo, mock_vector_store)

        result = await service.delete("doc_id")

        assert_that(result, is_(True))

    @pytest.mark.asyncio
    async def test_given_documents_when_listing_then_returns_paginated_response(self):
        mock_repo = MagicMock()
        now = datetime.now(UTC)
        mock_repo.get_by_enterprise = AsyncMock(
            return_value=(
                [
                    {
                        "id": "doc_1",
                        "enterprise_id": "enterprise_123",
                        "enterprise_level": True,
                        "project": "test project",
                        "user_id": "user_123",
                        "filename": "doc1.txt",
                        "content_type": "text/plain",
                        "file_size": 10,
                        "uploaded_at": now,
                    },
                    {
                        "id": "doc_2",
                        "enterprise_id": "enterprise_123",
                        "enterprise_level": True,
                        "project": "test project",
                        "user_id": "user_123",
                        "filename": "doc2.txt",
                        "content_type": "text/plain",
                        "file_size": 20,
                        "uploaded_at": now,
                    },
                ],
                2,
            )
        )
        mock_chunk_repo = MagicMock()

        mock_vector_store = MagicMock()
        mock_vector_store.aadd_documents = AsyncMock(return_value=None)
        mock_vector_store._collection = MagicMock()
        mock_vector_store._collection.delete_many = AsyncMock(
            return_value=MagicMock(deleted_count=0)
        )

        service = _make_document_service(mock_repo, mock_chunk_repo, mock_vector_store)

        result = await service.list_documents(enterprise_id="enterprise_123")

        assert_that(result.total, equal_to(2))
        assert_that(len(result.documents), equal_to(2))
        assert_that(result.has_more, is_(False))


class TestDocumentChunking:
    @pytest.mark.asyncio
    async def test_given_text_content_when_uploading_then_creates_chunks(self):
        mock_repo = MagicMock()
        mock_repo.create = AsyncMock(
            return_value={
                "id": "doc_id",
                "enterprise_id": "enterprise_123",
                "enterprise_level": True,
                "project": "project_abc",
                "user_id": "user_123",
                "filename": "test.txt",
                "content_type": "text/plain",
                "file_data": base64.b64encode(b"Some text content").decode("utf-8"),
                "text_content": "Some text content",
                "file_size": 17,
                "uploaded_at": datetime.now(UTC),
            }
        )
        mock_chunk_repo = MagicMock()
        mock_chunk_repo.create_many = AsyncMock(return_value=1)

        mock_vector_store = MagicMock()
        mock_vector_store.aadd_documents = AsyncMock(return_value=None)
        mock_vector_store._collection = MagicMock()
        mock_vector_store._collection.delete_many = AsyncMock(
            return_value=MagicMock(deleted_count=0)
        )

        service = _make_document_service(mock_repo, mock_chunk_repo, mock_vector_store)

        mock_file = MagicMock(spec=UploadFile)
        mock_file.filename = "test.txt"
        mock_file.content_type = "text/plain"
        mock_file.read = AsyncMock(return_value=b"Some text content")

        await service.upload(
            file=mock_file,
            enterprise_id="enterprise_123",
            user_id="user_123",
            project="project_abc",
        )

        mock_chunk_repo.create_many.assert_called_once()
        chunks = mock_chunk_repo.create_many.call_args[0][0]
        assert_that(chunks, has_length(greater_than(0)))

    @pytest.mark.asyncio
    async def test_given_text_content_when_chunking_then_chunks_have_required_metadata(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.create = AsyncMock(
            return_value={
                "id": "doc_123",
                "enterprise_id": "enterprise_abc",
                "enterprise_level": False,
                "project": "project_xyz",
                "user_id": "user_456",
                "filename": "document.txt",
                "content_type": "text/plain",
                "file_data": base64.b64encode(b"Content for chunking").decode("utf-8"),
                "text_content": "Content for chunking",
                "file_size": 20,
                "uploaded_at": datetime.now(UTC),
            }
        )
        mock_chunk_repo = MagicMock()
        mock_chunk_repo.create_many = AsyncMock(return_value=1)

        mock_vector_store = MagicMock()
        mock_vector_store.aadd_documents = AsyncMock(return_value=None)
        mock_vector_store._collection = MagicMock()
        mock_vector_store._collection.delete_many = AsyncMock(
            return_value=MagicMock(deleted_count=0)
        )

        service = _make_document_service(mock_repo, mock_chunk_repo, mock_vector_store)

        mock_file = MagicMock(spec=UploadFile)
        mock_file.filename = "document.txt"
        mock_file.content_type = "text/plain"
        mock_file.read = AsyncMock(return_value=b"Content for chunking")

        await service.upload(
            file=mock_file,
            enterprise_id="enterprise_abc",
            user_id="user_456",
            enterprise_level=False,
            internal_use_only=True,
            project="project_xyz",
        )

        chunks = mock_chunk_repo.create_many.call_args[0][0]
        first_chunk = chunks[0]

        # Verify required metadata fields
        assert_that(first_chunk["document_id"], equal_to("doc_123"))
        assert_that(first_chunk["enterprise_id"], equal_to("enterprise_abc"))
        assert_that(first_chunk["org_id"], equal_to("enterprise_abc"))
        assert_that(first_chunk["internal_use_only"], equal_to(True))
        assert_that(first_chunk["project"], equal_to("project_xyz"))
        assert_that(first_chunk["user_id"], equal_to("user_456"))
        assert_that(first_chunk["filename"], equal_to("document.txt"))
        assert_that(first_chunk["content_type"], equal_to("text/plain"))
        assert_that(first_chunk["chunk_index"], equal_to(0))
        assert_that("text" in first_chunk, is_(True))
        assert_that("created_at" in first_chunk, is_(True))
        assert_that("metadata" in first_chunk, is_(True))

    @pytest.mark.asyncio
    async def test_given_text_content_when_chunking_then_metadata_object_has_required_fields(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.create = AsyncMock(
            return_value={
                "id": "doc_meta",
                "enterprise_id": "ent_meta",
                "enterprise_level": True,
                "project": "proj_meta",
                "user_id": "user_meta",
                "filename": "meta.txt",
                "content_type": "text/plain",
                "file_data": base64.b64encode(b"Metadata test").decode("utf-8"),
                "text_content": "Metadata test",
                "file_size": 13,
                "uploaded_at": datetime.now(UTC),
            }
        )
        mock_chunk_repo = MagicMock()
        mock_chunk_repo.create_many = AsyncMock(return_value=1)

        mock_vector_store = MagicMock()
        mock_vector_store.aadd_documents = AsyncMock(return_value=None)
        mock_vector_store._collection = MagicMock()
        mock_vector_store._collection.delete_many = AsyncMock(
            return_value=MagicMock(deleted_count=0)
        )

        service = _make_document_service(mock_repo, mock_chunk_repo, mock_vector_store)

        mock_file = MagicMock(spec=UploadFile)
        mock_file.filename = "meta.txt"
        mock_file.content_type = "text/plain"
        mock_file.read = AsyncMock(return_value=b"Metadata test")

        await service.upload(
            file=mock_file,
            enterprise_id="ent_meta",
            user_id="user_meta",
            internal_use_only=True,
            project="proj_meta",
        )

        chunks = mock_chunk_repo.create_many.call_args[0][0]
        metadata = chunks[0]["metadata"]

        assert_that(metadata["document_id"], equal_to("doc_meta"))
        assert_that(metadata["enterprise_id"], equal_to("ent_meta"))
        assert_that(metadata["org_id"], equal_to("ent_meta"))
        assert_that(metadata["project"], equal_to("proj_meta"))
        assert_that(metadata["user_id"], equal_to("user_meta"))
        assert_that(metadata["internal_use_only"], equal_to(True))
        assert_that(metadata["chunk_index"], equal_to(0))

        vector_docs = mock_vector_store.aadd_documents.await_args.args[0]
        assert_that(vector_docs[0].metadata["internal_use_only"], equal_to(True))
        assert_that(vector_docs[0].metadata["content_type"], equal_to("text/plain"))

    @pytest.mark.asyncio
    async def test_given_empty_text_when_chunking_then_creates_no_chunks(self):
        mock_repo = MagicMock()
        mock_repo.create = AsyncMock(
            return_value={
                "id": "doc_empty",
                "enterprise_id": "enterprise_123",
                "enterprise_level": True,
                "project": "test project",
                "user_id": "user_123",
                "filename": "empty.txt",
                "content_type": "text/plain",
                "file_data": base64.b64encode(b"").decode("utf-8"),
                "text_content": "",
                "file_size": 0,
                "uploaded_at": datetime.now(UTC),
            }
        )
        mock_chunk_repo = MagicMock()
        mock_chunk_repo.create_many = AsyncMock(return_value=0)

        mock_vector_store = MagicMock()
        mock_vector_store.aadd_documents = AsyncMock(return_value=None)
        mock_vector_store._collection = MagicMock()
        mock_vector_store._collection.delete_many = AsyncMock(
            return_value=MagicMock(deleted_count=0)
        )

        service = _make_document_service(mock_repo, mock_chunk_repo, mock_vector_store)

        mock_file = MagicMock(spec=UploadFile)
        mock_file.filename = "empty.txt"
        mock_file.content_type = "text/plain"
        mock_file.read = AsyncMock(return_value=b"")

        await service.upload(
            file=mock_file, enterprise_id="enterprise_123", user_id="user_123"
        )

        chunks = mock_chunk_repo.create_many.call_args[0][0]
        assert_that(chunks, has_length(0))

    @pytest.mark.asyncio
    async def test_given_large_text_when_chunking_then_creates_multiple_chunks(self):
        large_text = "This is a paragraph. " * 200  # Create large text
        mock_repo = MagicMock()
        mock_repo.create = AsyncMock(
            return_value={
                "id": "doc_large",
                "enterprise_id": "enterprise_123",
                "enterprise_level": True,
                "project": "test project",
                "user_id": "user_123",
                "filename": "large.txt",
                "content_type": "text/plain",
                "file_data": base64.b64encode(large_text.encode()).decode("utf-8"),
                "text_content": large_text,
                "file_size": len(large_text),
                "uploaded_at": datetime.now(UTC),
            }
        )
        mock_chunk_repo = MagicMock()
        mock_chunk_repo.create_many = AsyncMock(return_value=5)

        mock_vector_store = MagicMock()
        mock_vector_store.aadd_documents = AsyncMock(return_value=None)
        mock_vector_store._collection = MagicMock()
        mock_vector_store._collection.delete_many = AsyncMock(
            return_value=MagicMock(deleted_count=0)
        )

        service = _make_document_service(mock_repo, mock_chunk_repo, mock_vector_store)

        mock_file = MagicMock(spec=UploadFile)
        mock_file.filename = "large.txt"
        mock_file.content_type = "text/plain"
        mock_file.read = AsyncMock(return_value=large_text.encode())

        await service.upload(
            file=mock_file, enterprise_id="enterprise_123", user_id="user_123"
        )

        chunks = mock_chunk_repo.create_many.call_args[0][0]
        assert_that(len(chunks), greater_than(1))
        # Verify chunk indices are sequential
        for i, chunk in enumerate(chunks):
            assert_that(chunk["chunk_index"], equal_to(i))

    @pytest.mark.asyncio
    async def test_given_document_when_deleting_then_also_deletes_chunks(self):
        mock_repo = MagicMock()
        mock_repo.get_by_id = AsyncMock(
            return_value={
                "id": "doc_to_delete",
                "enterprise_id": "enterprise_123",
                "file_size": 0,
            }
        )
        mock_repo.delete = AsyncMock(return_value=True)
        mock_chunk_repo = MagicMock()
        mock_chunk_repo.delete_by_document_id = AsyncMock(return_value=5)

        mock_vector_store = MagicMock()
        mock_vector_store.aadd_documents = AsyncMock(return_value=None)
        mock_vector_store._collection = MagicMock()
        mock_vector_store._collection.delete_many = AsyncMock(
            return_value=MagicMock(deleted_count=0)
        )

        service = _make_document_service(mock_repo, mock_chunk_repo, mock_vector_store)

        await service.delete("doc_to_delete")

        mock_chunk_repo.delete_by_document_id.assert_called_once_with("doc_to_delete")

    @pytest.mark.asyncio
    async def test_given_document_not_found_when_deleting_then_does_not_delete_chunks(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.get_by_id = AsyncMock(return_value=None)
        mock_repo.delete = AsyncMock(return_value=False)
        mock_chunk_repo = MagicMock()
        mock_chunk_repo.delete_by_document_id = AsyncMock()

        mock_vector_store = MagicMock()
        mock_vector_store.aadd_documents = AsyncMock(return_value=None)
        mock_vector_store._collection = MagicMock()
        mock_vector_store._collection.delete_many = AsyncMock(
            return_value=MagicMock(deleted_count=0)
        )

        service = _make_document_service(mock_repo, mock_chunk_repo, mock_vector_store)

        result = await service.delete("nonexistent_doc")

        assert_that(result, is_(False))
        mock_repo.delete.assert_not_called()
        mock_chunk_repo.delete_by_document_id.assert_not_called()

    @pytest.mark.asyncio
    async def test_given_chunk_creation_fails_when_uploading_then_rolls_back_document(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.create = AsyncMock(
            return_value={
                "id": "doc_rollback",
                "enterprise_id": "enterprise_123",
                "enterprise_level": True,
                "project": "test project",
                "user_id": "user_123",
                "filename": "test.txt",
                "content_type": "text/plain",
                "file_data": base64.b64encode(b"Test content").decode("utf-8"),
                "text_content": "Test content",
                "file_size": 12,
                "uploaded_at": datetime.now(UTC),
            }
        )
        mock_repo.delete = AsyncMock(return_value=True)

        mock_chunk_repo = MagicMock()
        mock_chunk_repo.create_many = AsyncMock(
            side_effect=Exception("Chunk creation failed")
        )
        mock_chunk_repo.delete_by_document_id = AsyncMock(return_value=None)

        mock_vector_store = MagicMock()
        mock_vector_store.aadd_documents = AsyncMock(return_value=None)
        mock_vector_store._collection = MagicMock()
        mock_vector_store._collection.delete_many = AsyncMock(
            return_value=MagicMock(deleted_count=0)
        )

        service = _make_document_service(mock_repo, mock_chunk_repo, mock_vector_store)

        mock_file = MagicMock(spec=UploadFile)
        mock_file.filename = "test.txt"
        mock_file.content_type = "text/plain"
        mock_file.read = AsyncMock(return_value=b"Test content")

        with pytest.raises(HTTPException) as exc_info:
            await service.upload(
                file=mock_file, enterprise_id="enterprise_123", user_id="user_123"
            )

        assert_that(exc_info.value.status_code, equal_to(500))
        assert_that(
            exc_info.value.detail, contains_string("Failed to create document chunks")
        )
        mock_repo.delete.assert_called_once_with("doc_rollback")
        mock_vector_store._collection.delete_many.assert_called_once_with(
            {
                "$or": [
                    {"document_id": "doc_rollback"},
                    {"metadata.document_id": "doc_rollback"},
                ]
            }
        )

    @pytest.mark.asyncio
    async def test_given_vector_store_indexing_fails_when_uploading_then_rolls_back_vector_store(
        self,
    ):
        mock_repo = MagicMock()
        mock_repo.create = AsyncMock(
            return_value={
                "id": "doc_vs_rollback",
                "enterprise_id": "enterprise_123",
                "enterprise_level": True,
                "project": "test project",
                "user_id": "user_123",
                "filename": "test.txt",
                "content_type": "text/plain",
                "file_data": base64.b64encode(b"Test content").decode("utf-8"),
                "text_content": "Test content",
                "file_size": 12,
                "uploaded_at": datetime.now(UTC),
            }
        )
        mock_repo.delete = AsyncMock(return_value=True)

        mock_chunk_repo = MagicMock()
        mock_chunk_repo.create_many = AsyncMock(return_value=1)
        mock_chunk_repo.delete_by_document_id = AsyncMock(return_value=None)

        mock_vector_store = MagicMock()
        mock_vector_store.aadd_documents = AsyncMock(
            side_effect=HTTPException(status_code=429, detail="Rate limit reached")
        )
        mock_vector_store._collection = MagicMock()
        mock_vector_store._collection.delete_many = MagicMock(
            return_value=MagicMock(deleted_count=0)
        )

        service = _make_document_service(mock_repo, mock_chunk_repo, mock_vector_store)

        mock_file = MagicMock(spec=UploadFile)
        mock_file.filename = "test.txt"
        mock_file.content_type = "text/plain"
        mock_file.read = AsyncMock(return_value=b"Test content")

        with pytest.raises(HTTPException) as exc_info:
            await service.upload(
                file=mock_file, enterprise_id="enterprise_123", user_id="user_123"
            )

        assert_that(exc_info.value.status_code, equal_to(429))
        mock_repo.delete.assert_called_once_with("doc_vs_rollback")
        mock_chunk_repo.delete_by_document_id.assert_called_once_with("doc_vs_rollback")
        mock_vector_store._collection.delete_many.assert_called_once_with(
            {
                "$or": [
                    {"document_id": "doc_vs_rollback"},
                    {"metadata.document_id": "doc_vs_rollback"},
                ]
            }
        )
