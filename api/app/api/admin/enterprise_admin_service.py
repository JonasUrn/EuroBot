import logging
from typing import Annotated

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import Depends, HTTPException

from app.api.admin.models import (
    CascadeDeleteResponse,
    EnterpriseDetail,
    EnterpriseSummary,
)
from app.api.audit.models import (
    AuditAction,
    AuditActorType,
    AuditResourceType,
)
from app.api.audit.service import AuditService
from app.api.auth.browser_session_repository import BrowserSessionRepository
from app.api.conversation.chat_message_repository import ChatMessageRepository
from app.api.conversation.conversation_repository import ConversationRepository
from app.api.conversation.websocket_manager import manager as ws_manager
from app.api.documents.chunk_repository import DocumentChunkRepository
from app.api.documents.repository import DocumentRepository
from app.api.enterprise.repository import EnterpriseRepository
from app.api.enterprise_settings.models import PlanType
from app.api.enterprise_settings.repository import OrgSettingsRepository
from app.api.infrastructure.email_invites.repository import AuthTokenRepository
from app.api.infrastructure.langchain.vector_store import (
    VectorStoreAdapter,
    get_vector_store,
)
from app.api.pii.repository import PiiVaultRepository
from app.api.user.repository import UserRepository

logger = logging.getLogger(__name__)


class EnterpriseAdminService:
    def __init__(
        self,
        enterprise_repo: Annotated[EnterpriseRepository, Depends()],
        user_repo: Annotated[UserRepository, Depends()],
        org_settings_repo: Annotated[OrgSettingsRepository, Depends()],
        conversation_repo: Annotated[ConversationRepository, Depends()],
        chat_message_repo: Annotated[ChatMessageRepository, Depends()],
        document_repo: Annotated[DocumentRepository, Depends()],
        chunk_repo: Annotated[DocumentChunkRepository, Depends()],
        auth_token_repo: Annotated[AuthTokenRepository, Depends()],
        browser_session_repo: Annotated[BrowserSessionRepository, Depends()],
        pii_vault_repo: Annotated[PiiVaultRepository, Depends()],
        vector_store: Annotated[VectorStoreAdapter, Depends(get_vector_store)],
        audit: Annotated[AuditService, Depends()],
    ):
        self.audit = audit
        self.enterprise_repo = enterprise_repo
        self.user_repo = user_repo
        self.org_settings_repo = org_settings_repo
        self.conversation_repo = conversation_repo
        self.chat_message_repo = chat_message_repo
        self.document_repo = document_repo
        self.chunk_repo = chunk_repo
        self.auth_token_repo = auth_token_repo
        self.browser_session_repo = browser_session_repo
        self.pii_vault_repo = pii_vault_repo
        self.vector_store = vector_store

    async def list_enterprises(self) -> list[EnterpriseSummary]:
        cursor = self.enterprise_repo.collection.find({}).sort("created_at", -1)
        summaries: list[EnterpriseSummary] = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            summaries.append(await self._build_summary(doc))
        return summaries

    async def get_detail(self, enterprise_id: str) -> EnterpriseDetail:
        doc = await self._get_enterprise_or_404(enterprise_id)
        summary = await self._build_summary(doc)
        return EnterpriseDetail(
            **summary.model_dump(),
            privacy_accepted_at=doc.get("privacy_accepted_at"),
            privacy_version=doc.get("privacy_version"),
        )

    async def cascade_delete(
        self, enterprise_id: str, actor_id: str | None = None
    ) -> CascadeDeleteResponse:
        try:
            ObjectId(enterprise_id)
        except InvalidId as e:
            raise HTTPException(status_code=404, detail="Enterprise not found") from e

        enterprise = await self.enterprise_repo.get_by_id(enterprise_id)

        conv_docs = await self._find_all(
            self.conversation_repo.collection, {"enterprise_id": enterprise_id}
        )
        conv_ids = [str(d["_id"]) for d in conv_docs]
        doc_docs = await self._find_all(
            self.document_repo.collection, {"enterprise_id": enterprise_id}
        )
        doc_ids = [str(d["_id"]) for d in doc_docs]
        user_docs = await self._find_all(
            self.user_repo.collection, {"enterprise_id": enterprise_id}
        )
        user_ids = [str(d["_id"]) for d in user_docs]
        browser_session_count = (
            await self.browser_session_repo.collection.count_documents(
                {"enterprise_id": enterprise_id}
            )
        )

        if (
            not enterprise
            and not conv_ids
            and not doc_ids
            and not user_ids
            and browser_session_count == 0
        ):
            return CascadeDeleteResponse(
                enterprise_id=enterprise_id,
                deleted={},
                already_deleted=True,
            )

        deleted: dict[str, int] = {}

        # 1) Close live WebSockets attached to these conversations
        ws_closed = 0
        for conv_id in conv_ids:
            sockets = list(ws_manager.active_connections.get(conv_id, set()))
            for sock in sockets:
                try:
                    await sock.close(code=4003)
                except Exception as e:
                    logger.warning("Failed to close WS during cascade delete: %s", e)
                ws_manager.disconnect(sock, conv_id)
                ws_closed += 1
        deleted["websockets_closed"] = ws_closed

        # 2) chat_messages by conversation_id
        if conv_ids:
            result = await self.chat_message_repo.collection.delete_many(
                {"conversation_id": {"$in": conv_ids}}
            )
            deleted["chat_messages"] = result.deleted_count
        else:
            deleted["chat_messages"] = 0

        # 3) conversations
        result = await self.conversation_repo.collection.delete_many(
            {"enterprise_id": enterprise_id}
        )
        deleted["conversations"] = result.deleted_count

        # 4) document_chunks + vector store
        if doc_ids:
            result = await self.chunk_repo.collection.delete_many(
                {"document_id": {"$in": doc_ids}}
            )
            deleted["document_chunks"] = result.deleted_count
            vector_failures = 0
            for doc_id in doc_ids:
                try:
                    await self.vector_store.delete_document(doc_id)
                except Exception as e:
                    vector_failures += 1
                    logger.exception(
                        "Failed deleting vectors for document %s: %s", doc_id, e
                    )
            deleted["vector_store_failures"] = vector_failures
        else:
            deleted["document_chunks"] = 0
            deleted["vector_store_failures"] = 0

        # 5) documents
        result = await self.document_repo.collection.delete_many(
            {"enterprise_id": enterprise_id}
        )
        deleted["documents"] = result.deleted_count

        # 6) auth_tokens by user_id
        if user_ids:
            result = await self.auth_token_repo.collection.delete_many(
                {"user_id": {"$in": user_ids}}
            )
            deleted["auth_tokens"] = result.deleted_count
        else:
            deleted["auth_tokens"] = 0

        # 6b) PII vault. Holds encrypted personal data keyed to this tenant's
        # conversations, so it is purged with them rather than left to age out
        # on its own TTL.
        result = await self.pii_vault_repo.collection.delete_many(
            {"enterprise_id": enterprise_id}
        )
        deleted["pii_token_map"] = result.deleted_count

        # 7) anonymous browser sessions
        result = await self.browser_session_repo.collection.delete_many(
            {"enterprise_id": enterprise_id}
        )
        deleted["anonymous_browser_sessions"] = result.deleted_count

        # 8) users
        result = await self.user_repo.collection.delete_many(
            {"enterprise_id": enterprise_id}
        )
        deleted["users"] = result.deleted_count

        # 9) enterprise_settings
        result = await self.org_settings_repo.collection.delete_many(
            {"enterprise_id": enterprise_id}
        )
        deleted["enterprise_settings"] = result.deleted_count

        # 10) enterprises
        if enterprise:
            ok = await self.enterprise_repo.delete(enterprise_id)
            deleted["enterprises"] = 1 if ok else 0
        else:
            deleted["enterprises"] = 0

        # 11) trailing sweep for chat_messages created during the race window
        if conv_ids:
            sweep = await self.chat_message_repo.collection.delete_many(
                {"conversation_id": {"$in": conv_ids}}
            )
            deleted["chat_messages"] += sweep.deleted_count

        await self._record_cascade_tombstones(enterprise_id, actor_id, deleted)

        return CascadeDeleteResponse(enterprise_id=enterprise_id, deleted=deleted)

    async def _record_cascade_tombstones(
        self, enterprise_id: str, actor_id: str | None, deleted: dict[str, int]
    ) -> None:
        """
        One tombstone per purged collection plus a summary, all content-free.

        Not `record_safe`: every one of these describes data that no longer
        exists, so a cascade delete that leaves no trail must surface as a failed
        request. The tenant's audit chain outlives the tenant by design -- it is
        the only remaining evidence the erasure happened.
        """
        for collection_name, count in deleted.items():
            # Operational counters, not collections; they belong in the summary.
            if collection_name in ("websockets_closed", "vector_store_failures"):
                continue
            await self.audit.record(
                action=AuditAction.ENTERPRISE_CASCADE_DELETE,
                resource_type=AuditResourceType.COLLECTION,
                actor_id=actor_id,
                actor_type=AuditActorType.PLATFORM_ADMIN,
                resource_id=collection_name,
                enterprise_id=enterprise_id,
                records_purged={collection_name: count},
            )

        await self.audit.record(
            action=AuditAction.ENTERPRISE_CASCADE_DELETE,
            resource_type=AuditResourceType.ENTERPRISE,
            actor_id=actor_id,
            actor_type=AuditActorType.PLATFORM_ADMIN,
            resource_id=enterprise_id,
            enterprise_id=enterprise_id,
            records_purged=dict(deleted),
        )

    async def _get_enterprise_or_404(self, enterprise_id: str) -> dict:
        doc = await self.enterprise_repo.get_by_id(enterprise_id)
        if not doc:
            raise HTTPException(status_code=404, detail="Enterprise not found")
        return doc

    async def _build_summary(self, enterprise: dict) -> EnterpriseSummary:
        enterprise_id = enterprise["id"]
        settings = await self.org_settings_repo.get_by_enterprise_id(enterprise_id)
        owner_email: str | None = None
        owner_id = enterprise.get("owner_id")
        if owner_id:
            owner = await self.user_repo.get_by_id(owner_id)
            if owner:
                owner_email = owner.get("email")

        user_count = await self.user_repo.collection.count_documents(
            {"enterprise_id": enterprise_id}
        )
        conversation_count = await self.conversation_repo.collection.count_documents(
            {"enterprise_id": enterprise_id}
        )
        document_count = await self.document_repo.collection.count_documents(
            {"enterprise_id": enterprise_id}
        )
        plan_type = PlanType((settings or {}).get("plan_type", PlanType.TRIAL.value))
        return EnterpriseSummary(
            id=enterprise_id,
            name=enterprise["name"],
            email=enterprise["email"],
            owner_email=owner_email,
            plan_type=plan_type,
            created_at=enterprise["created_at"],
            user_count=user_count,
            conversation_count=conversation_count,
            document_count=document_count,
            storage_used_bytes=int((settings or {}).get("storage_used_bytes", 0)),
            usage_embedding_cost=float(
                (settings or {}).get("usage_embedding_cost", 0.0)
            ),
            usage_reply_cost=float((settings or {}).get("usage_reply_cost", 0.0)),
        )

    @staticmethod
    async def _find_all(collection, query: dict) -> list[dict]:
        cursor = collection.find(query, {"_id": 1})
        return await cursor.to_list(length=None)
