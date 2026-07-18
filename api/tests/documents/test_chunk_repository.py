import pytest
from hamcrest import assert_that, equal_to, has_length, is_

from app.api.documents.chunk_repository import DocumentChunkRepository
from tests.documents.steps import ChunkDataBuilder


class TestDocumentChunkRepository:
    @pytest.mark.asyncio
    async def test_given_chunk_list_when_create_many_then_stores_all_chunks(
        self, test_db
    ):
        repo = DocumentChunkRepository(test_db)
        chunks = [
            ChunkDataBuilder()
            .with_document_id("doc_1")
            .with_chunk_index(0)
            .with_text("First chunk")
            .build(),
            ChunkDataBuilder()
            .with_document_id("doc_1")
            .with_chunk_index(1)
            .with_text("Second chunk")
            .build(),
            ChunkDataBuilder()
            .with_document_id("doc_1")
            .with_chunk_index(2)
            .with_text("Third chunk")
            .build(),
        ]

        result = await repo.create_many(chunks)

        assert_that(result, equal_to(3))

    @pytest.mark.asyncio
    async def test_given_empty_chunk_list_when_create_many_then_returns_zero(
        self, test_db
    ):
        repo = DocumentChunkRepository(test_db)

        result = await repo.create_many([])

        assert_that(result, equal_to(0))

    @pytest.mark.asyncio
    async def test_given_chunks_exist_when_delete_by_document_id_then_removes_all_matching(
        self, test_db
    ):
        repo = DocumentChunkRepository(test_db)
        doc_id = "doc_to_delete"
        chunks = [
            ChunkDataBuilder().with_document_id(doc_id).with_chunk_index(0).build(),
            ChunkDataBuilder().with_document_id(doc_id).with_chunk_index(1).build(),
            ChunkDataBuilder()
            .with_document_id("other_doc")
            .with_chunk_index(0)
            .build(),
        ]
        await repo.create_many(chunks)

        result = await repo.delete_by_document_id(doc_id)

        assert_that(result, equal_to(2))

    @pytest.mark.asyncio
    async def test_given_no_matching_chunks_when_delete_by_document_id_then_returns_zero(
        self, test_db
    ):
        repo = DocumentChunkRepository(test_db)

        result = await repo.delete_by_document_id("nonexistent_doc")

        assert_that(result, equal_to(0))

    @pytest.mark.asyncio
    async def test_given_chunks_with_different_enterprises_when_stored_then_preserves_metadata(
        self, test_db
    ):
        repo = DocumentChunkRepository(test_db)
        chunks = [
            ChunkDataBuilder()
            .with_document_id("doc_1")
            .with_enterprise_id("enterprise_a")
            .with_project("project_x")
            .with_chunk_index(0)
            .build(),
            ChunkDataBuilder()
            .with_document_id("doc_2")
            .with_enterprise_id("enterprise_b")
            .with_project("project_y")
            .with_chunk_index(0)
            .build(),
        ]

        result = await repo.create_many(chunks)

        assert_that(result, equal_to(2))
        # Verify chunks are stored with correct metadata
        stored = await repo.collection.find({}).to_list(length=100)
        assert_that(stored, has_length(2))

        enterprise_a_chunks = [
            c for c in stored if c["enterprise_id"] == "enterprise_a"
        ]
        assert_that(enterprise_a_chunks, has_length(1))
        assert_that(enterprise_a_chunks[0]["project"], equal_to("project_x"))
        assert_that(enterprise_a_chunks[0]["org_id"], equal_to("enterprise_a"))

    @pytest.mark.asyncio
    async def test_given_multiple_documents_when_delete_one_then_only_deletes_matching(
        self, test_db
    ):
        repo = DocumentChunkRepository(test_db)
        await repo.create_many(
            [
                ChunkDataBuilder()
                .with_document_id("doc_a")
                .with_chunk_index(0)
                .build(),
                ChunkDataBuilder()
                .with_document_id("doc_a")
                .with_chunk_index(1)
                .build(),
                ChunkDataBuilder()
                .with_document_id("doc_b")
                .with_chunk_index(0)
                .build(),
                ChunkDataBuilder()
                .with_document_id("doc_b")
                .with_chunk_index(1)
                .build(),
            ]
        )

        await repo.delete_by_document_id("doc_a")

        remaining = await repo.collection.find({}).to_list(length=100)
        assert_that(remaining, has_length(2))
        assert_that(all(c["document_id"] == "doc_b" for c in remaining), is_(True))
