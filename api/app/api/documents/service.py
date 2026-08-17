import asyncio
import base64
import io
from datetime import UTC, datetime
from typing import Annotated

from docx import Document
from fastapi import Depends, HTTPException, UploadFile
from langchain_core.documents import Document as LangChainDocument
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from app.api.audit.models import (
    AuditAction,
    AuditActorType,
    AuditResourceType,
    AuditStatus,
)
from app.api.audit.service import AuditService
from app.api.documents.chunk_repository import DocumentChunkRepository
from app.api.documents.models import (
    DocumentExcerptResponse,
    DocumentListResponse,
    DocumentUploadResponse,
    DocumentViewResponse,
)
from app.api.documents.repository import DocumentRepository
from app.api.enterprise_settings.service import OrgSettingsService
from app.api.infrastructure.cost_calculator import calculate_embedding_cost
from app.api.infrastructure.langchain.token_counter import get_token_counter
from app.api.infrastructure.langchain.vector_store import (
    VectorStoreAdapter,
    get_vector_store,
)
from app.api.infrastructure.security import EncryptionService, get_encryption_service
from app.api.pii.service import PiiService
from app.config import config

MAX_FILE_SIZE = 10 * 1024 * 1024

ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
}


class DocumentService:
    def __init__(
        self,
        repository: Annotated[DocumentRepository, Depends()],
        chunk_repository: Annotated[DocumentChunkRepository, Depends()],
        vector_store: Annotated[VectorStoreAdapter, Depends(get_vector_store)],
        org_settings_service: Annotated[OrgSettingsService, Depends()],
        audit: Annotated[AuditService, Depends()],
        pii: Annotated[PiiService, Depends()],
        encryption: Annotated[EncryptionService, Depends(get_encryption_service)],
    ):
        self.repository = repository
        self.chunk_repository = chunk_repository
        self.vector_store = vector_store
        self.org_settings_service = org_settings_service
        self.audit = audit
        self.pii = pii
        self.encryption = encryption

    async def upload(
        self,
        file: UploadFile,
        enterprise_id: str,
        user_id: str,
        enterprise_level: bool = True,
        internal_use_only: bool = False,
        project: str = "test project",
    ) -> DocumentUploadResponse:
        content_type = file.content_type or ""
        filename = file.filename or "uploaded-file"
        self._validate_content_type(content_type)

        file_bytes = await file.read()
        self._validate_file_size(len(file_bytes))

        text_content = self._extract_redacted_text(file_bytes, content_type)
        chunks = self._chunk_text(text_content)
        embedding_cost = self._estimate_embedding_cost(chunks)
        await self.org_settings_service.ensure_can_embed(enterprise_id, embedding_cost)
        await self.org_settings_service.ensure_storage_available(
            enterprise_id, len(file_bytes)
        )
        file_data = self._encrypt_file_data(file_bytes)

        now = datetime.now(UTC)
        document_dict = {
            "enterprise_id": enterprise_id,
            "enterprise_level": enterprise_level,
            "internal_use_only": internal_use_only,
            "project": project,
            "user_id": user_id,
            "filename": filename,
            "content_type": content_type,
            "file_data": file_data,
            "file_data_encrypted": True,
            "text_content": text_content,
            "file_size": len(file_bytes),
            "uploaded_at": now,
        }

        result = await self.repository.create(document_dict)

        try:
            chunk_documents = self._build_chunk_documents(
                chunks=chunks,
                document_id=result["id"],
                enterprise_id=enterprise_id,
                user_id=user_id,
                enterprise_level=enterprise_level,
                internal_use_only=internal_use_only,
                project=project,
                filename=filename,
                content_type=content_type,
            )
            await self.chunk_repository.create_many(chunk_documents)

            # Index chunks in vector database with embeddings
            await self._index_chunks_in_vector_store(
                chunks=chunks,
                document_id=result["id"],
                enterprise_id=enterprise_id,
                internal_use_only=internal_use_only,
                project=project,
                filename=filename,
                content_type=content_type,
            )
            await self.org_settings_service.add_usage_cost(
                enterprise_id, embedding_cost=embedding_cost
            )
            await self.org_settings_service.add_storage_usage(
                enterprise_id, len(file_bytes)
            )
        except HTTPException:
            # Rollback: delete the document, chunks, and vector store entries if any step fails
            await self.repository.delete(result["id"])
            await self.chunk_repository.delete_by_document_id(result["id"])
            await self._delete_from_vector_store(result["id"])
            await self._audit_document(
                AuditAction.DOCUMENT_UPLOAD,
                result["id"],
                enterprise_id,
                user_id,
                status=AuditStatus.FAILURE,
            )
            raise
        except Exception as e:
            # Rollback: delete the document, chunks, and vector store entries if any step fails
            await self.repository.delete(result["id"])
            await self.chunk_repository.delete_by_document_id(result["id"])
            await self._delete_from_vector_store(result["id"])
            await self._audit_document(
                AuditAction.DOCUMENT_UPLOAD,
                result["id"],
                enterprise_id,
                user_id,
                status=AuditStatus.FAILURE,
            )
            raise HTTPException(
                status_code=500, detail=f"Failed to create document chunks: {str(e)}"
            ) from e

        await self._audit_document(
            AuditAction.DOCUMENT_UPLOAD, result["id"], enterprise_id, user_id
        )
        return self._to_upload_response(result)

    async def get_by_id(self, document_id: str) -> DocumentViewResponse | None:
        result = await self.repository.get_by_id(document_id)
        if result:
            return self._to_view_response(result)
        return None

    async def get_excerpt_by_id(
        self, document_id: str
    ) -> DocumentExcerptResponse | None:
        result = await self.repository.get_by_id(document_id)
        if result:
            return self._to_excerpt_response(result)
        return None

    async def list_documents(
        self,
        enterprise_id: str,
        page: int = 1,
        page_size: int = 20,
        project: str | None = None,
        internal_use_only: bool | None = None,
    ) -> DocumentListResponse:
        skip = (page - 1) * page_size

        if project:
            documents, total = await self.repository.get_by_enterprise_and_project(
                enterprise_id=enterprise_id,
                project=project,
                skip=skip,
                limit=page_size,
                internal_use_only=internal_use_only,
            )
        else:
            documents, total = await self.repository.get_by_enterprise(
                enterprise_id=enterprise_id,
                skip=skip,
                limit=page_size,
                internal_use_only=internal_use_only,
            )

        return DocumentListResponse(
            documents=[self._to_upload_response(d) for d in documents],
            total=total,
            page=page,
            page_size=page_size,
            has_more=(skip + len(documents)) < total,
        )

    async def delete(self, document_id: str, actor_id: str | None = None) -> bool:
        document = await self.repository.get_by_id(document_id)
        if not document:
            return False

        chunks_purged = await self.chunk_repository.delete_by_document_id(document_id)
        await self._delete_from_vector_store(document_id)

        deleted = await self.repository.delete(document_id)
        if not deleted:
            raise HTTPException(
                status_code=500,
                detail="Failed to finalize document deletion. Please retry.",
            )
        await self.org_settings_service.add_storage_usage(
            document["enterprise_id"], -int(document.get("file_size", 0))
        )
        # Tombstone. Not `record_safe`: the data is already gone at this point,
        # so a purge that leaves no record must surface as a failed request
        # rather than a silent success.
        await self.audit.record(
            action=AuditAction.DOCUMENT_DELETE,
            resource_type=AuditResourceType.DOCUMENT,
            actor_id=actor_id,
            actor_type=AuditActorType.USER,
            resource_id=document_id,
            enterprise_id=document["enterprise_id"],
            records_purged={
                "documents": 1,
                "document_chunks": chunks_purged,
            },
        )
        return True

    async def update(
        self,
        document_id: str,
        file: UploadFile,
        enterprise_id: str,
        user_id: str,
        enterprise_level: bool = True,
        project: str = "test project",
    ) -> DocumentUploadResponse | None:
        existing = await self.repository.get_by_id(document_id)
        if not existing:
            return None

        content_type = file.content_type or ""
        filename = file.filename or "uploaded-file"
        self._validate_content_type(content_type)
        file_bytes = await file.read()
        self._validate_file_size(len(file_bytes))

        text_content = self._extract_redacted_text(file_bytes, content_type)
        chunks = self._chunk_text(text_content)
        embedding_cost = self._estimate_embedding_cost(chunks)
        storage_delta = len(file_bytes) - int(existing.get("file_size", 0))
        await self.org_settings_service.ensure_can_embed(enterprise_id, embedding_cost)
        await self.org_settings_service.ensure_storage_available(
            enterprise_id, storage_delta
        )
        file_data = self._encrypt_file_data(file_bytes)
        now = datetime.now(UTC)

        await self.chunk_repository.delete_by_document_id(document_id)
        await self._delete_from_vector_store(document_id)

        update_payload = {
            "enterprise_id": enterprise_id,
            "enterprise_level": enterprise_level,
            "internal_use_only": bool(existing.get("internal_use_only", False)),
            "project": project,
            "user_id": user_id,
            "filename": filename,
            "content_type": content_type,
            "file_data": file_data,
            "file_data_encrypted": True,
            "text_content": text_content,
            "file_size": len(file_bytes),
            "uploaded_at": now,
        }
        updated = await self.repository.update(document_id, update_payload)
        if not updated:
            return None

        chunk_documents = self._build_chunk_documents(
            chunks=chunks,
            document_id=document_id,
            enterprise_id=enterprise_id,
            user_id=user_id,
            enterprise_level=enterprise_level,
            internal_use_only=bool(existing.get("internal_use_only", False)),
            project=project,
            filename=filename,
            content_type=content_type,
        )
        await self.chunk_repository.create_many(chunk_documents)
        await self._index_chunks_in_vector_store(
            chunks=chunks,
            document_id=document_id,
            enterprise_id=enterprise_id,
            internal_use_only=bool(existing.get("internal_use_only", False)),
            project=project,
            filename=filename,
            content_type=content_type,
        )
        await self.org_settings_service.add_usage_cost(
            enterprise_id, embedding_cost=embedding_cost
        )
        await self.org_settings_service.add_storage_usage(enterprise_id, storage_delta)
        await self._audit_document(
            AuditAction.DOCUMENT_UPDATE, document_id, enterprise_id, user_id
        )
        return self._to_upload_response(updated)

    async def _audit_document(
        self,
        action: AuditAction,
        document_id: str,
        enterprise_id: str,
        actor_id: str | None,
        status: AuditStatus = AuditStatus.SUCCESS,
    ) -> None:
        """
        Records a document event. Uses `record_safe` because these paths create
        or replace data rather than destroy it -- failing the request when the
        audit write fails would leave an orphaned upload behind and invite a
        retry that duplicates it. Deletions do not use this helper; they raise.
        """
        await self.audit.record_safe(
            action=action,
            resource_type=AuditResourceType.DOCUMENT,
            actor_id=actor_id,
            actor_type=AuditActorType.USER,
            resource_id=document_id,
            enterprise_id=enterprise_id,
            status=status,
        )

    def _validate_content_type(self, content_type: str) -> None:
        if content_type not in ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type: {content_type}. Allowed types: PDF, DOCX, TXT",
            )

    def _validate_file_size(self, size: int) -> None:
        if size > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=400,
                detail=f"File size exceeds maximum allowed size of {MAX_FILE_SIZE // (1024 * 1024)}MB",
            )

    def _extract_redacted_text(self, file_bytes: bytes, content_type: str) -> str:
        """
        The single point where uploaded text is cleaned.

        Everything downstream -- the stored `text_content`, the chunks, the
        embeddings and therefore the vectors -- derives from this return value,
        so redacting here is what keeps personal data out of the knowledge base
        without needing a call at each of those sites.

        Unlike the chat path this is irreversible: no vault entry, nothing to
        hydrate back. A knowledge-base document is consulted for years by
        arbitrary future conversations, and a reversible mapping for it would be
        an unbounded second copy of the personal data it contains.
        """
        return self.pii.redact(self._extract_text(file_bytes, content_type))

    def _encrypt_file_data(self, file_bytes: bytes) -> str:
        """
        The original upload, encrypted at rest (Art. 32).

        The original is kept rather than dropped because it is the customer's
        own record and EuroBot is a processor; what it must not do is feed it to
        a third-party model, and the redacted text above is what guarantees
        that. Admin preview and download read it back through
        `_decrypt_file_data`.
        """
        return self.encryption.encrypt_at_rest(
            base64.b64encode(file_bytes).decode("utf-8")
        )

    def _decrypt_file_data(self, data: dict) -> str:
        """
        Documents uploaded before encryption was introduced carry no
        `file_data_encrypted` marker and are stored as plain base64. They are
        returned as-is so existing knowledge bases keep rendering without a
        migration; they are re-encrypted whenever the document is next updated.
        """
        file_data = data.get("file_data", "")
        if not data.get("file_data_encrypted") or not file_data:
            return file_data
        return self.encryption.decrypt_at_rest(file_data)

    def _extract_text(self, file_bytes: bytes, content_type: str) -> str:
        if content_type == "application/pdf":
            return self._extract_pdf_text(file_bytes)
        elif (
            content_type
            == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ):
            return self._extract_docx_text(file_bytes)
        elif content_type == "text/plain":
            return file_bytes.decode("utf-8", errors="ignore")
        return ""

    def _extract_pdf_text(self, file_bytes: bytes) -> str:
        pdf_file = io.BytesIO(file_bytes)
        reader = PdfReader(pdf_file)
        text_parts = []
        for page in reader.pages:
            text_parts.append(page.extract_text() or "")
        return "\n".join(text_parts)

    def _extract_docx_text(self, file_bytes: bytes) -> str:
        docx_file = io.BytesIO(file_bytes)
        doc = Document(docx_file)
        text_parts = []
        for paragraph in doc.paragraphs:
            text_parts.append(paragraph.text)
        return "\n".join(text_parts)

    def _chunk_text(self, text: str) -> list[str]:
        if not text.strip():
            return []
        chunk_size = int(config["chunk_size"])
        chunk_overlap = int(config["chunk_overlap"])
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", " ", "."],
        )
        return splitter.split_text(text)

    def _build_chunk_documents(
        self,
        chunks: list[str],
        document_id: str,
        enterprise_id: str,
        user_id: str,
        enterprise_level: bool,
        internal_use_only: bool,
        project: str,
        filename: str,
        content_type: str,
    ) -> list[dict]:
        now = datetime.now(UTC)
        documents = []
        for index, chunk_text in enumerate(chunks):
            documents.append(
                {
                    "document_id": document_id,
                    "enterprise_id": enterprise_id,
                    "org_id": enterprise_id,
                    "enterprise_level": enterprise_level,
                    "internal_use_only": internal_use_only,
                    "project": project,
                    "user_id": user_id,
                    "filename": filename,
                    "content_type": content_type,
                    "chunk_index": index,
                    "text": chunk_text,
                    "metadata": {
                        "document_id": document_id,
                        "enterprise_id": enterprise_id,
                        "org_id": enterprise_id,
                        "project": project,
                        "user_id": user_id,
                        "filename": filename,
                        "content_type": content_type,
                        "internal_use_only": internal_use_only,
                        "chunk_index": index,
                    },
                    "created_at": now,
                }
            )
        return documents

    def _estimate_embedding_cost(self, chunks: list[str]) -> float:
        token_counter = get_token_counter()
        token_count = sum(token_counter.count_tokens(chunk) for chunk in chunks)
        return calculate_embedding_cost(
            token_count=token_count,
            provider=config.get("embedding_provider", "openai"),
            model=config.get("embedding_model", "text-embedding-3-small"),
        )

    async def _index_chunks_in_vector_store(
        self,
        chunks: list[str],
        document_id: str,
        enterprise_id: str,
        internal_use_only: bool,
        project: str,
        filename: str,
        content_type: str,
    ) -> None:
        """Index document chunks in the vector database with embeddings."""
        if not chunks:
            return

        # Create LangChain documents with metadata for vector indexing
        langchain_docs = [
            LangChainDocument(
                page_content=chunk_text,
                metadata={
                    "document_id": document_id,
                    "enterprise_id": enterprise_id,
                    "org_id": enterprise_id,
                    "project": project,
                    "filename": filename,
                    "content_type": content_type,
                    "internal_use_only": internal_use_only,
                    "chunk_index": index,
                },
            )
            for index, chunk_text in enumerate(chunks)
        ]
        ids = [f"{document_id}:{index}" for index in range(len(chunks))]

        vector_store = self.vector_store

        max_attempts = 3
        for attempt in range(1, max_attempts + 1):
            try:
                # Add documents to vector store (embeddings generated automatically)
                await vector_store.aadd_documents(langchain_docs, ids=ids)
                return
            except Exception as e:
                message = str(e).lower()
                is_rate_limit = (
                    "rate limit" in message
                    or "too many requests" in message
                    or "429" in message
                )
                if not is_rate_limit or attempt == max_attempts:
                    if is_rate_limit:
                        raise HTTPException(
                            status_code=429,
                            detail="Embedding service rate limit reached. Please retry shortly.",
                        ) from e
                    raise
                await asyncio.sleep(2**attempt)

    async def _delete_from_vector_store(self, document_id: str) -> None:
        """Delete all chunks for a document from the vector database."""
        try:
            await self.vector_store.delete_document(document_id)
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail="Failed to delete document vectors. Please retry.",
            ) from e

    def _to_upload_response(self, data: dict) -> DocumentUploadResponse:
        return DocumentUploadResponse(
            id=data["id"],
            enterprise_id=data["enterprise_id"],
            enterprise_level=data["enterprise_level"],
            internal_use_only=bool(data.get("internal_use_only", False)),
            project=data["project"],
            user_id=data["user_id"],
            filename=data["filename"],
            content_type=data["content_type"],
            file_size=data["file_size"],
            uploaded_at=data["uploaded_at"],
        )

    def _to_view_response(self, data: dict) -> DocumentViewResponse:
        return DocumentViewResponse(
            id=data["id"],
            enterprise_id=data["enterprise_id"],
            enterprise_level=data["enterprise_level"],
            internal_use_only=bool(data.get("internal_use_only", False)),
            project=data["project"],
            user_id=data["user_id"],
            filename=data["filename"],
            content_type=data["content_type"],
            file_size=data["file_size"],
            text_content=data["text_content"],
            file_data=self._decrypt_file_data(data),
            uploaded_at=data["uploaded_at"],
        )

    def _to_excerpt_response(self, data: dict) -> DocumentExcerptResponse:
        return DocumentExcerptResponse(
            id=data["id"],
            enterprise_id=data["enterprise_id"],
            enterprise_level=data["enterprise_level"],
            internal_use_only=bool(data.get("internal_use_only", False)),
            project=data["project"],
            user_id=data["user_id"],
            filename=data["filename"],
            content_type=data["content_type"],
            file_size=data["file_size"],
            text_content=data["text_content"],
            uploaded_at=data["uploaded_at"],
        )
