import logging
import random
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException

from app.api.audit.models import (
    AuditAction,
    AuditActorType,
    AuditResourceType,
    actor_type_for_role,
)
from app.api.audit.service import AuditService
from app.api.conversation.chat_message_repository import ChatMessageRepository
from app.api.conversation.conversation_models import (
    ConversationListResponse,
    ConversationMode,
    ConversationResponse,
    ConversationScope,
    ConversationStatus,
    ConversationSummaryResponse,
    ConversationUpdate,
)
from app.api.conversation.conversation_repository import ConversationRepository
from app.api.conversation.enterprise_events_manager import (
    manager as enterprise_events_manager,
)
from app.api.conversation.websocket_manager import manager
from app.api.enterprise_settings.service import OrgSettingsService
from app.api.infrastructure.languages import (
    DEFAULT_LANGUAGE_CODE,
    normalize_language,
    strings_for,
)
from app.api.notifications.models import NotificationType
from app.api.notifications.service import NotificationService
from app.api.pii.repository import PiiVaultRepository
from app.api.user.models import UserRole
from app.api.user.service import UserService
from app.config import config

logger = logging.getLogger(__name__)

# Scopes that are relative to one agent, so they need an employee id.
PERSONAL_SCOPES = frozenset(
    {ConversationScope.MINE.value, ConversationScope.MINE_OR_UNASSIGNED.value}
)


class ConversationService:
    def __init__(
        self,
        repository: Annotated[ConversationRepository, Depends()],
        message_repository: Annotated[ChatMessageRepository, Depends()],
        user_service: Annotated[UserService, Depends()],
        notification_service: Annotated[NotificationService, Depends()],
        org_settings_service: Annotated[OrgSettingsService, Depends()],
        audit: Annotated[AuditService, Depends()],
        pii_vault_repository: Annotated[PiiVaultRepository, Depends()],
    ):
        self.repository = repository
        self.message_repository = message_repository
        self.user_service = user_service
        self.notification_service = notification_service
        self.org_settings_service = org_settings_service
        self.audit = audit
        self.pii_vault_repository = pii_vault_repository

    async def create(
        self,
        user_id: str,
        enterprise_id: str,
        mode: ConversationMode = ConversationMode.CUSTOMER,
    ) -> ConversationResponse:
        now = datetime.now(UTC)
        user = await self.user_service.get_by_id(user_id)
        # Seeded from the org default, then owned by the conversation. A new
        # conversation always resets to the default -- there is deliberately no
        # cross-conversation memory of a previous choice.
        language = await self._default_language_for(enterprise_id)
        conversation_dict = {
            "user_id": user_id,
            "enterprise_id": enterprise_id,
            "mode": mode.value,
            "language": language,
            "creator_email": user.email if user else None,
            "title": None,
            "status": ConversationStatus.BOT.value,
            "created_at": now,
            "updated_at": now,
            "last_user_message_at": None,
        }
        result = await self.repository.create(conversation_dict)

        if mode == ConversationMode.CUSTOMER:
            greeting = random.choice(strings_for(language).greetings)
            try:
                await self.message_repository.create(
                    {
                        "conversation_id": result["id"],
                        "enterprise_id": enterprise_id,
                        "role": "assistant",
                        "content": greeting,
                        "response_type": "neutral",
                        "total_tokens": None,
                        "model_provider": config["model_provider"],
                        "model_name": config["model_name"],
                        # Art. 50(2): the greeting is machine-produced too.
                        "ai_generated": True,
                        "created_at": now,
                    }
                )
            except Exception as e:
                # Type only: a Mongo write error echoes the rejected document,
                # which is the greeting message record.
                logger.warning("Failed to save greeting message: %s", type(e).__name__)

        conversation_response = self._to_response(result)
        await enterprise_events_manager.broadcast(
            {
                "type": "conversation_upsert",
                "conversation": conversation_response.model_dump(mode="json"),
            },
            enterprise_id,
        )
        return conversation_response

    async def _default_language_for(self, enterprise_id: str) -> str:
        try:
            settings = await self.org_settings_service.get_by_enterprise_id(
                enterprise_id
            )
            return normalize_language(settings.default_language)
        except Exception as e:
            logger.warning("Failed to load default language: %s", type(e).__name__)
            return DEFAULT_LANGUAGE_CODE

    async def set_language(
        self, conversation_id: str, user_id: str, language: str
    ) -> ConversationResponse:
        """
        Change the reply language of one conversation.

        Ownership check matches `open()`: only the person whose conversation it
        is may change it. The code is checked against the org's *enabled* list,
        not just the registry -- a visitor must not be able to select a
        language the organisation has not turned on and has therefore not
        written fallback copy for.
        """
        conversation = await self.repository.get_by_id(conversation_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
        if conversation["user_id"] != user_id:
            raise HTTPException(status_code=403, detail="Insufficient permissions")

        settings = await self.org_settings_service.get_by_enterprise_id(
            conversation["enterprise_id"]
        )
        normalized = normalize_language(language)
        if normalized not in settings.enabled_languages:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Language '{normalized}' is not enabled for this organization"
                ),
            )

        result = await self.repository.update(
            conversation_id,
            {"language": normalized, "updated_at": datetime.now(UTC)},
        )
        if not result:
            raise HTTPException(status_code=404, detail="Conversation not found")

        conversation_response = self._to_response(result)
        # The employee reads the language off the conversation object, so the
        # inbox has to hear about the change the same way it hears about a
        # status change.
        await enterprise_events_manager.broadcast(
            {
                "type": "conversation_upsert",
                "conversation": conversation_response.model_dump(mode="json"),
            },
            conversation_response.enterprise_id,
        )
        return conversation_response

    async def get_by_id(self, conversation_id: str) -> ConversationResponse | None:
        result = await self.repository.get_by_id(conversation_id)
        if result:
            return self._to_response(result)
        return None

    async def list_conversations(
        self,
        user_id: str,
        page: int = 1,
        page_size: int = 20,
        status: ConversationStatus | None = None,
        mode: ConversationMode | None = None,
    ) -> ConversationListResponse:
        skip = (page - 1) * page_size
        status_value = status.value if status else None
        mode_value = mode.value if mode else None

        conversations, total = await self.repository.get_by_user(
            user_id=user_id,
            status=status_value,
            mode=mode_value,
            skip=skip,
            limit=page_size,
        )
        summaries = await self._to_summaries(conversations)

        return ConversationListResponse(
            conversations=summaries,
            total=total,
            page=page,
            page_size=page_size,
            has_more=(skip + len(conversations)) < total,
        )

    async def update(
        self, conversation_id: str, data: ConversationUpdate
    ) -> ConversationResponse | None:
        update_dict = {}
        if data.title is not None:
            update_dict["title"] = data.title
        if not update_dict:
            return await self.get_by_id(conversation_id)

        update_dict["updated_at"] = datetime.now(UTC)
        result = await self.repository.update(conversation_id, update_dict)
        if result:
            return self._to_response(result)
        return None

    async def delete(self, conversation_id: str, actor_id: str | None = None) -> bool:
        # Read the conversation before the purge: after it, there is nothing
        # left to attribute the tombstone to.
        conversation = await self.repository.get_by_id(conversation_id)
        messages_purged = await self.message_repository.delete_by_conversation(
            conversation_id
        )
        # The vault would expire on its own within 24h, but leaving decryptable
        # personal data behind after an explicit delete is exactly what a
        # right-to-erasure request is not allowed to do.
        vault_purged = await self.pii_vault_repository.delete_by_conversation(
            conversation_id
        )
        deleted = await self.repository.delete(conversation_id)

        # Tombstone. Deliberately not `record_safe`: the messages are already
        # gone, so a purge that leaves no record must fail the request.
        await self.audit.record(
            action=AuditAction.CONVERSATION_DELETE,
            resource_type=AuditResourceType.CONVERSATION,
            actor_id=actor_id,
            actor_type=AuditActorType.USER,
            resource_id=conversation_id,
            enterprise_id=(conversation or {}).get("enterprise_id"),
            records_purged={
                "conversations": 1 if deleted else 0,
                "chat_messages": messages_purged,
                "pii_token_map": vault_purged,
            },
        )
        return deleted

    async def list_org_conversations(
        self,
        enterprise_id: str,
        page: int = 1,
        page_size: int = 20,
        status: ConversationStatus | None = None,
        mode: ConversationMode | None = ConversationMode.CUSTOMER,
        scope: ConversationScope | None = None,
        employee_id: str | None = None,
    ) -> ConversationListResponse:
        skip = (page - 1) * page_size
        status_value = status.value if status else None
        mode_value = mode.value if mode else None
        scope_value = scope.value if scope else None

        if scope_value in PERSONAL_SCOPES and not employee_id:
            raise HTTPException(
                status_code=400,
                detail="An employee is required for this assignment scope",
            )

        conversations, total = await self.repository.get_by_enterprise(
            enterprise_id=enterprise_id,
            status=status_value,
            mode=mode_value,
            scope=scope_value,
            employee_id=employee_id,
            skip=skip,
            limit=page_size,
        )
        summaries = await self._to_summaries(conversations)

        return ConversationListResponse(
            conversations=summaries,
            total=total,
            page=page,
            page_size=page_size,
            has_more=(skip + len(conversations)) < total,
        )

    async def open(self, conversation_id: str, user_id: str) -> ConversationResponse:
        conversation = await self.repository.get_by_id(conversation_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
        if conversation["user_id"] != user_id:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        if conversation["status"] == ConversationStatus.CLOSED.value:
            raise HTTPException(
                status_code=409, detail="Cannot reopen a closed conversation"
            )
        if conversation["status"] == ConversationStatus.EMPLOYEE.value:
            raise HTTPException(
                status_code=409,
                detail="Conversation is already handled by an employee",
            )
        if conversation["status"] == ConversationStatus.OPEN.value:
            return self._to_response(conversation)
        now = datetime.now(UTC)
        result = await self.repository.update(
            conversation_id,
            {
                "status": ConversationStatus.OPEN.value,
                "updated_at": now,
                "last_user_message_at": now,
            },
        )
        if not result:
            raise HTTPException(status_code=404, detail="Conversation not found")
        conversation_response = self._to_response(result)
        await manager.broadcast(
            {"type": "status_change", "status": ConversationStatus.OPEN.value},
            conversation_id,
        )
        await enterprise_events_manager.broadcast(
            {
                "type": "conversation_upsert",
                "conversation": conversation_response.model_dump(mode="json"),
            },
            conversation_response.enterprise_id,
        )
        await self.notification_service.notify_new_ticket(
            enterprise_id=conversation_response.enterprise_id,
            conversation_id=conversation_response.id,
            preview_text=f"New support request from {conversation_response.creator_email or 'a customer'}",
        )
        return conversation_response

    async def assign(
        self,
        conversation_id: str,
        employee_id: str,
        employee_email: str | None,
        employee_enterprise_id: str,
        actor_id: str | None = None,
        actor_role: UserRole | None = None,
    ) -> ConversationResponse:
        """
        Claim an open, unassigned conversation.

        `actor_id` and `actor_role` describe who performed the assignment,
        which is not always the person being assigned: an admin using
        `assign-to` gives a ticket to someone else. Both are recorded.
        """
        conversation = await self.repository.get_by_id(conversation_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
        if conversation["enterprise_id"] != employee_enterprise_id:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        if conversation["status"] != ConversationStatus.OPEN.value:
            raise HTTPException(
                status_code=409, detail="Only open conversations can be assigned"
            )
        if conversation.get("assigned_employee_id"):
            raise HTTPException(status_code=409, detail="Conversation already assigned")

        # The checks above give a useful error message; this is the one that
        # actually decides. Two agents clicking at once both reach here, and
        # exactly one wins, because the "still open and unassigned" condition
        # is part of the update filter rather than a read that already
        # happened.
        result = await self.repository.claim(
            conversation_id, employee_id, employee_email
        )
        if not result:
            raise HTTPException(status_code=409, detail="Conversation already assigned")
        conversation_response = self._to_response(result)
        await self._record_assignment(
            AuditAction.CONVERSATION_ASSIGN,
            conversation_id=conversation_id,
            enterprise_id=conversation_response.enterprise_id,
            actor_id=actor_id or employee_id,
            actor_role=actor_role,
        )
        await manager.broadcast(
            {"type": "status_change", "status": ConversationStatus.EMPLOYEE.value},
            conversation_id,
        )
        await enterprise_events_manager.broadcast(
            {
                "type": "conversation_upsert",
                "conversation": conversation_response.model_dump(mode="json"),
            },
            conversation_response.enterprise_id,
        )
        await self.notification_service.notify_user(
            user_id=employee_id,
            enterprise_id=conversation_response.enterprise_id,
            notification_type=NotificationType.ASSIGNED,
            conversation_id=conversation_response.id,
            preview_text=f"You were assigned a ticket from {conversation_response.creator_email or 'a customer'}",
        )
        return conversation_response

    async def reassign(
        self,
        conversation_id: str,
        employee_id: str,
        employee_email: str | None,
        actor_id: str,
        actor_enterprise_id: str,
    ) -> ConversationResponse:
        """
        Admin-only: move a ticket to another agent regardless of who holds it.

        There was no reassign path at all before. `assign` requires
        `status == open`, and `unassign` requires the caller to *be* the
        assignee, so a ticket belonging to an employee who has gone home could
        not be moved by anyone.

        Deliberately does **not** emit the visitor-facing "this specialist is
        no longer available" message that `unassign` injects: nobody is going
        away, the ticket goes straight to another agent, and telling the
        customer otherwise would be false.
        """
        conversation = await self.repository.get_by_id(conversation_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
        if conversation["enterprise_id"] != actor_enterprise_id:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        if conversation["status"] == ConversationStatus.CLOSED.value:
            raise HTTPException(
                status_code=409, detail="Cannot reassign a closed conversation"
            )

        result = await self.repository.force_assign(
            conversation_id, employee_id, employee_email
        )
        if not result:
            raise HTTPException(status_code=404, detail="Conversation not found")

        conversation_response = self._to_response(result)
        await self._record_assignment(
            AuditAction.CONVERSATION_REASSIGN,
            conversation_id=conversation_id,
            enterprise_id=conversation_response.enterprise_id,
            actor_id=actor_id,
            actor_role=UserRole.ADMIN,
        )
        await manager.broadcast(
            {"type": "status_change", "status": ConversationStatus.EMPLOYEE.value},
            conversation_id,
        )
        await enterprise_events_manager.broadcast(
            {
                "type": "conversation_upsert",
                "conversation": conversation_response.model_dump(mode="json"),
            },
            conversation_response.enterprise_id,
        )
        await self.notification_service.notify_user(
            user_id=employee_id,
            enterprise_id=conversation_response.enterprise_id,
            notification_type=NotificationType.ASSIGNED,
            conversation_id=conversation_response.id,
            preview_text=(
                "You were assigned a ticket from "
                f"{conversation_response.creator_email or 'a customer'}"
            ),
        )
        return conversation_response

    async def unassign(
        self,
        conversation_id: str,
        employee_id: str,
        actor_role: UserRole | None = None,
        actor_enterprise_id: str | None = None,
    ) -> ConversationResponse:
        """
        Release a ticket back to the queue.

        An employee may only release their own. An admin may release any
        ticket in their enterprise -- otherwise a ticket assigned to someone
        who has left is unreachable, since `unassign` was the only path back
        to `open` and it demanded you be the assignee.
        """
        conversation = await self.repository.get_by_id(conversation_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
        is_admin = actor_role in (UserRole.ADMIN, UserRole.OWNER)
        if is_admin:
            if conversation["enterprise_id"] != actor_enterprise_id:
                raise HTTPException(status_code=403, detail="Insufficient permissions")
        elif conversation.get("assigned_employee_id") != employee_id:
            raise HTTPException(
                status_code=403,
                detail="Only the assigned employee can unassign this conversation",
            )
        if conversation["status"] == ConversationStatus.CLOSED.value:
            raise HTTPException(
                status_code=409, detail="Cannot unassign a closed conversation"
            )

        result = await self.repository.unassign(conversation_id)
        if not result:
            raise HTTPException(status_code=404, detail="Conversation not found")

        await self._record_assignment(
            AuditAction.CONVERSATION_UNASSIGN,
            conversation_id=conversation_id,
            enterprise_id=conversation["enterprise_id"],
            actor_id=employee_id,
            actor_role=actor_role,
        )

        # Localised off the conversation. This string was hardcoded English
        # before the registry existed, so a Lithuanian visitor read it in
        # English at the one moment the conversation was already going wrong.
        system_message_content = strings_for(
            conversation.get("language")
        ).specialist_unavailable
        system_message = None
        try:
            system_message = await self.message_repository.create(
                {
                    "conversation_id": conversation_id,
                    "enterprise_id": conversation["enterprise_id"],
                    "role": "assistant",
                    "content": system_message_content,
                    "response_type": "neutral",
                    "total_tokens": None,
                    "model_provider": config["model_provider"],
                    "model_name": config["model_name"],
                    "ai_generated": True,
                    "created_at": datetime.now(UTC),
                }
            )
        except Exception as e:
            logger.warning("Failed to save unassign system message: %s", e)

        conversation_response = self._to_response(result)
        await manager.broadcast(
            {
                "type": "message",
                "role": "assistant",
                "content": system_message_content,
                "id": system_message["id"] if system_message else None,
                "conversation_id": conversation_id,
                "enterprise_id": conversation["enterprise_id"],
                "created_at": (
                    system_message["created_at"].isoformat()
                    if system_message and system_message.get("created_at")
                    else datetime.now(UTC).isoformat()
                ),
            },
            conversation_id,
        )

        await manager.broadcast(
            {"type": "status_change", "status": ConversationStatus.OPEN.value},
            conversation_id,
        )

        await enterprise_events_manager.broadcast(
            {
                "type": "conversation_upsert",
                "conversation": conversation_response.model_dump(mode="json"),
            },
            conversation_response.enterprise_id,
        )

        return conversation_response

    async def close(
        self, conversation_id: str, employee_id: str
    ) -> ConversationResponse:
        conversation = await self.repository.get_by_id(conversation_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
        if conversation.get("assigned_employee_id") != employee_id:
            raise HTTPException(
                status_code=403,
                detail="Only the assigned employee can close this conversation",
            )
        if conversation["status"] == ConversationStatus.CLOSED.value:
            return self._to_response(conversation)

        result = await self.repository.update(
            conversation_id,
            {
                "status": ConversationStatus.CLOSED.value,
                "updated_at": datetime.now(UTC),
            },
        )
        if not result:
            raise HTTPException(status_code=404, detail="Conversation not found")

        conversation_response = self._to_response(result)
        await manager.broadcast(
            {"type": "status_change", "status": ConversationStatus.CLOSED.value},
            conversation_id,
        )

        await enterprise_events_manager.broadcast(
            {
                "type": "conversation_upsert",
                "conversation": conversation_response.model_dump(mode="json"),
            },
            conversation_response.enterprise_id,
        )

        return conversation_response

    async def _record_assignment(
        self,
        action: AuditAction,
        *,
        conversation_id: str,
        enterprise_id: str,
        actor_id: str | None,
        actor_role: UserRole | None,
    ) -> None:
        """
        Record who was given access to which conversation.

        `record_safe`, not `record`: an audit outage must not make a ticket
        un-assignable mid-shift. It is loud in the logs instead. `AuditRecord`
        is `extra="forbid"`, so only these identifiers can be attached -- no
        message text, no customer email.
        """
        await self.audit.record_safe(
            action=action,
            resource_type=AuditResourceType.CONVERSATION,
            actor_id=actor_id,
            actor_type=(
                AuditActorType.USER
                if actor_role is None
                else actor_type_for_role(actor_role)
            ),
            resource_id=conversation_id,
            enterprise_id=enterprise_id,
        )

    def _to_response(self, data: dict) -> ConversationResponse:
        return ConversationResponse(
            id=data["id"],
            user_id=data["user_id"],
            enterprise_id=data["enterprise_id"],
            mode=ConversationMode(data.get("mode", ConversationMode.CUSTOMER.value)),
            language=normalize_language(data.get("language")),
            creator_email=data.get("creator_email"),
            title=data.get("title"),
            status=ConversationStatus(data["status"]),
            assigned_employee_id=data.get("assigned_employee_id"),
            assigned_employee_email=data.get("assigned_employee_email"),
            created_at=data["created_at"],
            updated_at=data["updated_at"],
            last_user_message_at=data.get("last_user_message_at"),
        )

    async def _to_summaries(
        self, conversations: list[dict]
    ) -> list[ConversationSummaryResponse]:
        latest = await self.message_repository.get_latest_by_conversations(
            [conversation["id"] for conversation in conversations]
        )
        summaries = []
        for conversation in conversations:
            response = self._to_response(conversation)
            message = latest.get(conversation["id"])
            preview = None
            if message:
                preview = " ".join(str(message.get("content", "")).split())[:120]
            summaries.append(
                ConversationSummaryResponse(
                    **response.model_dump(),
                    last_message_preview=preview or None,
                    last_message_at=message.get("created_at") if message else None,
                )
            )
        return summaries
