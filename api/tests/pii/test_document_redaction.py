import base64
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import UploadFile
from hamcrest import assert_that, contains_string, equal_to, is_, is_not

from app.api.documents.service import DocumentService
from app.api.enterprise_settings.models import PlanType
from app.api.infrastructure.security import get_encryption_service
from app.api.pii.repository import PiiVaultRepository
from app.api.pii.service import PiiService
from tests.audit.steps import mock_audit_service
from tests.pii.steps import VALID_EMAILS, VALID_IBANS, VALID_LT_PERSONAL_CODES

DOCUMENT_TEXT = (
    "Refund policy\n"
    f"Contact {VALID_EMAILS[0]} for escalations.\n"
    f"Example claimant: personal code {VALID_LT_PERSONAL_CODES[0]}, "
    f"account {VALID_IBANS[0]}.\n"
)


def _make_service(test_db) -> tuple[DocumentService, dict]:
    mock_repo = MagicMock()
    mock_repo.create = AsyncMock(
        side_effect=lambda document: {**document, "id": "doc_1"}
    )

    mock_chunk_repo = MagicMock()
    mock_chunk_repo.create_many = AsyncMock(return_value=0)

    mock_vector_store = MagicMock()
    mock_vector_store.aadd_documents = AsyncMock(return_value=None)
    mock_vector_store.delete_document = AsyncMock(return_value=None)

    mock_org_settings_service = MagicMock()
    mock_org_settings_service.ensure_can_embed = AsyncMock(return_value=None)
    mock_org_settings_service.ensure_storage_available = AsyncMock(return_value=None)
    mock_org_settings_service.add_usage_cost = AsyncMock(return_value=None)
    mock_org_settings_service.add_storage_usage = AsyncMock(return_value=None)
    mock_org_settings_service.get_usage_summary = AsyncMock(
        return_value=SimpleNamespace(plan_type=PlanType.TRIAL)
    )

    service = DocumentService(
        mock_repo,
        mock_chunk_repo,
        mock_vector_store,
        mock_org_settings_service,
        mock_audit_service(),
        PiiService(PiiVaultRepository(test_db)),
        get_encryption_service(),
    )
    return service, {
        "repo": mock_repo,
        "chunk_repo": mock_chunk_repo,
        "vector_store": mock_vector_store,
    }


def _upload_file(text: str) -> MagicMock:
    file = MagicMock(spec=UploadFile)
    file.filename = "policy.txt"
    file.content_type = "text/plain"
    file.read = AsyncMock(return_value=text.encode("utf-8"))
    return file


class TestDocumentRedaction:
    @pytest.mark.asyncio
    async def test_given_pii_laden_document_when_uploaded_then_stored_text_redacted(
        self, test_db
    ):
        service, mocks = _make_service(test_db)

        await service.upload(
            file=_upload_file(DOCUMENT_TEXT), enterprise_id="ent_1", user_id="user_1"
        )

        stored = mocks["repo"].create.await_args_list[0].args[0]
        for value in (VALID_EMAILS[0], VALID_IBANS[0], VALID_LT_PERSONAL_CODES[0]):
            assert_that(stored["text_content"], is_not(contains_string(value)))
        assert_that(stored["text_content"], contains_string("[EMAIL]"))
        assert_that(stored["text_content"], contains_string("[PERSONAL_CODE]"))

    @pytest.mark.asyncio
    async def test_given_pii_laden_document_when_uploaded_then_chunks_redacted(
        self, test_db
    ):
        service, mocks = _make_service(test_db)

        await service.upload(
            file=_upload_file(DOCUMENT_TEXT), enterprise_id="ent_1", user_id="user_1"
        )

        chunks = mocks["chunk_repo"].create_many.await_args_list[0].args[0]
        combined = " ".join(chunk["text"] for chunk in chunks)
        assert_that(combined, is_not(contains_string(VALID_EMAILS[0])))
        assert_that(combined, is_not(contains_string(VALID_IBANS[0])))

    @pytest.mark.asyncio
    async def test_given_pii_laden_document_when_uploaded_then_vectors_redacted(
        self, test_db
    ):
        service, mocks = _make_service(test_db)

        await service.upload(
            file=_upload_file(DOCUMENT_TEXT), enterprise_id="ent_1", user_id="user_1"
        )

        indexed = mocks["vector_store"].aadd_documents.await_args_list[0].args[0]
        combined = " ".join(document.page_content for document in indexed)
        assert_that(combined, is_not(contains_string(VALID_EMAILS[0])))
        assert_that(combined, contains_string("[EMAIL]"))

    @pytest.mark.asyncio
    async def test_given_redacted_document_then_no_vault_entry_is_written(
        self, test_db
    ):
        # The whole difference from the chat path: nothing is stored that could
        # turn `[EMAIL]` back into an address.
        service, _ = _make_service(test_db)

        await service.upload(
            file=_upload_file(DOCUMENT_TEXT), enterprise_id="ent_1", user_id="user_1"
        )

        rows = await PiiVaultRepository(test_db).get_by_conversation("doc_1")
        assert_that(rows, equal_to([]))


class TestOriginalFileEncryption:
    @pytest.mark.asyncio
    async def test_given_upload_when_stored_then_file_data_is_encrypted(self, test_db):
        service, mocks = _make_service(test_db)

        await service.upload(
            file=_upload_file(DOCUMENT_TEXT), enterprise_id="ent_1", user_id="user_1"
        )

        stored = mocks["repo"].create.await_args_list[0].args[0]
        plain = base64.b64encode(DOCUMENT_TEXT.encode("utf-8")).decode("utf-8")
        assert_that(stored["file_data"], is_not(equal_to(plain)))
        assert_that(stored["file_data_encrypted"], is_(True))
        assert_that(
            get_encryption_service().decrypt_at_rest(stored["file_data"]),
            equal_to(plain),
        )

    @pytest.mark.asyncio
    async def test_given_encrypted_document_when_viewed_then_original_comes_back(
        self, test_db
    ):
        service, mocks = _make_service(test_db)
        plain = base64.b64encode(DOCUMENT_TEXT.encode("utf-8")).decode("utf-8")
        mocks["repo"].get_by_id = AsyncMock(
            return_value={
                "id": "doc_1",
                "enterprise_id": "ent_1",
                "enterprise_level": True,
                "internal_use_only": False,
                "project": "p",
                "user_id": "user_1",
                "filename": "policy.txt",
                "content_type": "text/plain",
                "file_size": 10,
                "text_content": "redacted",
                "file_data": get_encryption_service().encrypt_at_rest(plain),
                "file_data_encrypted": True,
                "uploaded_at": datetime.now(UTC),
            }
        )

        result = await service.get_by_id("doc_1")

        assert_that(result.file_data, equal_to(plain))

    @pytest.mark.asyncio
    async def test_given_legacy_plaintext_document_when_viewed_then_returned_as_is(
        self, test_db
    ):
        # Documents uploaded before encryption carry no marker. They must keep
        # rendering rather than fail to decrypt.
        service, mocks = _make_service(test_db)
        plain = base64.b64encode(b"legacy").decode("utf-8")
        mocks["repo"].get_by_id = AsyncMock(
            return_value={
                "id": "doc_1",
                "enterprise_id": "ent_1",
                "enterprise_level": True,
                "internal_use_only": False,
                "project": "p",
                "user_id": "user_1",
                "filename": "old.txt",
                "content_type": "text/plain",
                "file_size": 6,
                "text_content": "legacy",
                "file_data": plain,
                "uploaded_at": datetime.now(UTC),
            }
        )

        result = await service.get_by_id("doc_1")

        assert_that(result.file_data, equal_to(plain))
