import logging
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, HTTPException

from app.api.audit.models import (
    AuditAction,
    AuditResourceType,
    actor_type_for_role,
)
from app.api.audit.service import AuditService
from app.api.auth.browser_session_repository import BrowserSessionRepository
from app.api.consent.repository import ConsentRepository
from app.api.conversation.chat_message_repository import ChatMessageRepository
from app.api.conversation.conversation_repository import ConversationRepository
from app.api.conversation.websocket_manager import manager as ws_manager
from app.api.infrastructure.email_invites.repository import AuthTokenRepository
from app.api.infrastructure.security import get_encryption_service
from app.api.notifications.repository import NotificationRepository
from app.api.pii.repository import PiiVaultRepository
from app.api.pii.service import PiiService
from app.api.user.data_rights_models import (
    DataExport,
    ErasureTokenResponse,
    ExportedConsent,
    ExportedConversation,
    ExportedMessage,
    ExportedNotification,
    ExportedProfile,
)
from app.api.user.erasure_token_repository import ErasureTokenRepository
from app.api.user.models import UserResponse
from app.api.user.repository import UserRepository
from app.config import config

logger = logging.getLogger(__name__)

# Roles whose messages are machine-produced, for the Art. 50(2) export marker.
_AI_ROLES = {"assistant"}


class DataRightsService:
    """
    GDPR Art. 15/17/20 for a single data subject.

    Scoping is the whole security story here: every query below is keyed on the
    `user_id` taken from the caller's own token, never from a path or body
    parameter. For an anonymous widget user that token is the only thing that
    identifies them, which is precisely what Art. 11 contemplates -- the
    controller is not required to acquire more identifying data just to service
    a rights request, and doing so would create the very profile the widget
    exists to avoid.

    Note on the vector store: a user erasure deliberately touches no vectors.
    Everything indexed is enterprise-owned -- uploaded documents (redacted
    irreversibly at ingestion by Task C2) and `conversation_knowledge`
    summaries, which are generated from already-masked transcripts and so carry
    tokens rather than personal data. There is no per-user vector to remove, so
    there is no partial-erasure risk to guard against on that path.
    """

    def __init__(
        self,
        user_repo: Annotated[UserRepository, Depends()],
        conversation_repo: Annotated[ConversationRepository, Depends()],
        chat_message_repo: Annotated[ChatMessageRepository, Depends()],
        notification_repo: Annotated[NotificationRepository, Depends()],
        consent_repo: Annotated[ConsentRepository, Depends()],
        pii_vault_repo: Annotated[PiiVaultRepository, Depends()],
        auth_token_repo: Annotated[AuthTokenRepository, Depends()],
        browser_session_repo: Annotated[BrowserSessionRepository, Depends()],
        erasure_token_repo: Annotated[ErasureTokenRepository, Depends()],
        pii: Annotated[PiiService, Depends()],
        audit: Annotated[AuditService, Depends()],
    ):
        self.user_repo = user_repo
        self.conversation_repo = conversation_repo
        self.chat_message_repo = chat_message_repo
        self.notification_repo = notification_repo
        self.consent_repo = consent_repo
        self.pii_vault_repo = pii_vault_repo
        self.auth_token_repo = auth_token_repo
        self.browser_session_repo = browser_session_repo
        self.erasure_token_repo = erasure_token_repo
        self.pii = pii
        self.audit = audit

    # ------------------------------------------------------------------ export

    async def export(self, user: UserResponse) -> DataExport:
        conversations = await self._export_conversations(user.id)
        consents = [
            ExportedConsent(
                consent_type=row["consent_type"],
                policy_version=row["policy_version"],
                consent_given_at=row["consent_given_at"],
                withdrawn_at=row.get("withdrawn_at"),
            )
            for row in await self.consent_repo.list_for_user(user.id)
        ]

        notification_docs, _ = await self.notification_repo.get_for_user(
            user.id, skip=0, limit=1000
        )
        notifications = [
            ExportedNotification(
                notification_type=doc.get("notification_type", ""),
                conversation_id=doc.get("conversation_id"),
                preview_text=doc.get("preview_text"),
                created_at=doc["created_at"],
            )
            for doc in notification_docs
        ]

        await self.audit.record_safe(
            action=AuditAction.DATA_EXPORT,
            resource_type=AuditResourceType.USER,
            actor_id=user.id,
            actor_type=actor_type_for_role(user.role),
            resource_id=user.id,
            enterprise_id=user.enterprise_id,
        )
        # The transcript is stored masked and this response hydrates it. The
        # reader is the data subject, so it is theirs to see -- but it is still
        # the moment personal data leaves the store in the clear, and the read
        # path records that consistently (see conversation/router.py).
        await self.audit.record_safe(
            action=AuditAction.PII_REHYDRATE,
            resource_type=AuditResourceType.USER,
            actor_id=user.id,
            actor_type=actor_type_for_role(user.role),
            resource_id=user.id,
            enterprise_id=user.enterprise_id,
        )

        return DataExport(
            generated_at=datetime.now(UTC),
            policy_version=config["privacy_policy_version"],
            profile=ExportedProfile(
                id=user.id,
                email=user.email,
                role=str(user.role),
                enterprise_id=user.enterprise_id,
                created_at=user.created_at,
                privacy_accepted_at=user.privacy_accepted_at,
                privacy_version=user.privacy_version,
            ),
            conversations=conversations,
            consents=consents,
            notifications=notifications,
        )

    async def _export_conversations(self, user_id: str) -> list[ExportedConversation]:
        conversation_docs = await self._conversations_for_user(user_id)

        exported: list[ExportedConversation] = []
        for conversation in conversation_docs:
            conversation_id = str(conversation["_id"])
            messages, _ = await self.chat_message_repo.get_by_conversation(
                conversation_id, skip=0, limit=1000
            )
            # One vault read per conversation rather than one per message.
            contents = await self.pii.unmask_all(
                [message.get("content", "") for message in messages],
                conversation_id=conversation_id,
            )
            exported.append(
                ExportedConversation(
                    id=conversation_id,
                    title=conversation.get("title"),
                    status=conversation.get("status", ""),
                    mode=conversation.get("mode", ""),
                    created_at=conversation["created_at"],
                    messages=[
                        ExportedMessage(
                            role=message.get("role", ""),
                            content=content,
                            created_at=message["created_at"],
                            # Task F3 stores the marker on the message itself.
                            # The role derivation stays as the fallback so
                            # transcripts written before F3 still export marked.
                            ai_generated=message.get(
                                "ai_generated", message.get("role") in _AI_ROLES
                            ),
                        )
                        for message, content in zip(messages, contents, strict=True)
                    ],
                )
            )
        return exported

    # ----------------------------------------------------------------- erasure

    async def issue_erasure_token(self, user: UserResponse) -> ErasureTokenResponse:
        """
        Step one of two.

        The confirmation exists because this endpoint is reachable with an
        anonymous widget bearer token held in browser storage. A single
        captured token should not be enough to irreversibly destroy someone's
        data, so the destructive call additionally requires a secret that only
        exists for a few minutes and only after a deliberate request.
        """
        token = secrets.token_urlsafe(32)
        expires_at = datetime.now(UTC) + timedelta(
            seconds=config["erasure_token_ttl_seconds"]
        )
        await self.erasure_token_repo.issue(
            token_hash=get_encryption_service().hash_secret(token),
            user_id=user.id,
            expires_at=expires_at,
        )
        return ErasureTokenResponse(confirmation_token=token, expires_at=expires_at)

    async def erase(
        self, user: UserResponse, *, confirmation_token: str
    ) -> dict[str, int]:
        consumed = await self.erasure_token_repo.consume(
            token_hash=get_encryption_service().hash_secret(confirmation_token),
            user_id=user.id,
            now=datetime.now(UTC),
        )
        if not consumed:
            raise HTTPException(
                status_code=400,
                detail="Invalid or expired confirmation token",
            )

        conversation_docs = await self._conversations_for_user(user.id)
        conversation_ids = [str(doc["_id"]) for doc in conversation_docs]

        deleted: dict[str, int] = {}

        # 1) Close live sockets first, so nothing can append to a conversation
        #    while it is being purged.
        closed = 0
        for conversation_id in conversation_ids:
            for socket in list(
                ws_manager.active_connections.get(conversation_id, set())
            ):
                try:
                    await socket.close(code=4003)
                except Exception as error:
                    logger.warning(
                        "Failed to close WS during erasure: %s", type(error).__name__
                    )
                ws_manager.disconnect(socket, conversation_id)
                closed += 1
        deleted["websockets_closed"] = closed

        # 2) Messages and the vault entries that hydrate them.
        if conversation_ids:
            result = await self.chat_message_repo.collection.delete_many(
                {"conversation_id": {"$in": conversation_ids}}
            )
            deleted["chat_messages"] = result.deleted_count
            result = await self.pii_vault_repo.collection.delete_many(
                {"conversation_id": {"$in": conversation_ids}}
            )
            deleted["pii_token_map"] = result.deleted_count
        else:
            deleted["chat_messages"] = 0
            deleted["pii_token_map"] = 0

        # 3) Conversations.
        result = await self.conversation_repo.collection.delete_many(
            {"user_id": user.id}
        )
        deleted["conversations"] = result.deleted_count

        # 4) Notifications addressed to this user.
        result = await self.notification_repo.collection.delete_many(
            {"user_id": user.id}
        )
        deleted["notifications"] = result.deleted_count

        # 5) Credentials: password-reset/invite tokens, resume credentials and
        #    any unspent erasure confirmations.
        result = await self.auth_token_repo.collection.delete_many({"user_id": user.id})
        deleted["auth_tokens"] = result.deleted_count
        result = await self.browser_session_repo.collection.delete_many(
            {"user_id": user.id}
        )
        deleted["anonymous_browser_sessions"] = result.deleted_count
        deleted["erasure_tokens"] = await self.erasure_token_repo.delete_by_user(
            user.id
        )

        # 6) Consent records. These are evidence about processing that is now
        #    gone, and the audit tombstone below carries that evidence forward
        #    without naming what was processed -- so keeping the consent rows
        #    would retain an identifier for a person who asked to be forgotten.
        deleted["consent_records"] = await self.consent_repo.delete_by_user(user.id)

        # 7) The user document itself, last: everything above is keyed on it.
        deleted["users"] = 1 if await self.user_repo.delete(user.id) else 0

        # 8) Trailing sweep for anything written into these conversations
        #    during the window above.
        if conversation_ids:
            sweep = await self.chat_message_repo.collection.delete_many(
                {"conversation_id": {"$in": conversation_ids}}
            )
            deleted["chat_messages"] += sweep.deleted_count

        await self._record_tombstones(user, deleted)
        return deleted

    async def _record_tombstones(
        self, user: UserResponse, deleted: dict[str, int]
    ) -> None:
        """
        Content-free tombstones, one per purged collection plus a summary.

        `record` rather than `record_safe`, matching the enterprise cascade
        delete: every one of these describes data that no longer exists, so an
        erasure that leaves no trail has to surface as a failed request. The
        audit chain is the only remaining evidence the erasure happened, and
        the user it describes is already gone.
        """
        actor_type = actor_type_for_role(user.role)
        for collection_name, count in deleted.items():
            if collection_name == "websockets_closed":
                continue
            await self.audit.record(
                action=AuditAction.DATA_ERASURE,
                resource_type=AuditResourceType.COLLECTION,
                actor_id=user.id,
                actor_type=actor_type,
                resource_id=collection_name,
                enterprise_id=user.enterprise_id,
                records_purged={collection_name: count},
            )

        await self.audit.record(
            action=AuditAction.DATA_ERASURE,
            resource_type=AuditResourceType.USER,
            actor_id=user.id,
            actor_type=actor_type,
            resource_id=user.id,
            enterprise_id=user.enterprise_id,
            records_purged=dict(deleted),
        )

    async def _conversations_for_user(self, user_id: str) -> list[dict]:
        cursor = self.conversation_repo.collection.find({"user_id": user_id})
        return await cursor.to_list(length=None)
