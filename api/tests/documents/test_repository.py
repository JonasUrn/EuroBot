import pytest
from hamcrest import assert_that, equal_to, has_key, has_length, is_, is_not, none

from app.api.documents.repository import DocumentRepository
from tests.documents.steps import DocumentDataBuilder


class TestDocumentRepository:
    @pytest.mark.asyncio
    async def test_given_valid_document_data_when_creating_then_stores_and_returns_with_id(
        self, test_db
    ):
        repo = DocumentRepository(test_db)
        document_data = DocumentDataBuilder().with_filename("test.txt").build()

        result = await repo.create(document_data)

        assert_that(result, has_key("id"))
        assert_that(result["filename"], equal_to("test.txt"))

    @pytest.mark.asyncio
    async def test_given_existing_document_when_get_by_id_then_returns_document(
        self, test_db
    ):
        repo = DocumentRepository(test_db)
        document_data = DocumentDataBuilder().with_filename("fetch.txt").build()
        created = await repo.create(document_data)

        result = await repo.get_by_id(created["id"])

        assert_that(result, is_not(none()))
        assert_that(result["filename"], equal_to("fetch.txt"))

    @pytest.mark.asyncio
    async def test_given_nonexistent_id_when_get_by_id_then_returns_none(self, test_db):
        repo = DocumentRepository(test_db)

        result = await repo.get_by_id("507f1f77bcf86cd799439011")

        assert_that(result, is_(none()))

    @pytest.mark.asyncio
    async def test_given_multiple_documents_when_get_by_enterprise_then_returns_all(
        self, test_db
    ):
        repo = DocumentRepository(test_db)
        enterprise_id = "enterprise_123"
        await repo.create(
            DocumentDataBuilder()
            .with_enterprise_id(enterprise_id)
            .with_filename("doc1.txt")
            .build()
        )
        await repo.create(
            DocumentDataBuilder()
            .with_enterprise_id(enterprise_id)
            .with_filename("doc2.txt")
            .build()
        )
        await repo.create(
            DocumentDataBuilder()
            .with_enterprise_id("other_enterprise")
            .with_filename("doc3.txt")
            .build()
        )

        documents, total = await repo.get_by_enterprise(enterprise_id)

        assert_that(total, equal_to(2))
        assert_that(documents, has_length(2))

    @pytest.mark.asyncio
    async def test_given_existing_document_when_delete_then_removes_document(
        self, test_db
    ):
        repo = DocumentRepository(test_db)
        document_data = DocumentDataBuilder().build()
        created = await repo.create(document_data)

        result = await repo.delete(created["id"])

        assert_that(result, is_(True))
        assert_that(await repo.get_by_id(created["id"]), is_(none()))

    @pytest.mark.asyncio
    async def test_given_documents_with_different_projects_when_get_by_enterprise_and_project_then_filters_correctly(
        self, test_db
    ):
        repo = DocumentRepository(test_db)
        enterprise_id = "enterprise_456"
        await repo.create(
            DocumentDataBuilder()
            .with_enterprise_id(enterprise_id)
            .with_project("project_a")
            .build()
        )
        await repo.create(
            DocumentDataBuilder()
            .with_enterprise_id(enterprise_id)
            .with_project("project_a")
            .build()
        )
        await repo.create(
            DocumentDataBuilder()
            .with_enterprise_id(enterprise_id)
            .with_project("project_b")
            .build()
        )

        documents, total = await repo.get_by_enterprise_and_project(
            enterprise_id, "project_a"
        )

        assert_that(total, equal_to(2))
        assert_that(documents, has_length(2))
