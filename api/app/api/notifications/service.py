from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends

from app.api.conversation.user_events_manager import (
    manager as user_events_manager,
)
from app.api.notifications.models import (
    NotificationListResponse,
    NotificationResponse,
    NotificationType,
)
from app.api.notifications.repository import NotificationRepository
from app.api.user.models import UserRole
from app.api.user.repository import UserRepository


class NotificationService:
    def __init__(
        self,
        repository: Annotated[NotificationRepository, Depends()],
        user_repository: Annotated[UserRepository, Depends()],
    ):
        self.repository = repository
        self.user_repository = user_repository

    async def notify_new_ticket(
        self,
        enterprise_id: str,
        conversation_id: str,
        preview_text: str,
    ) -> None:
        users = await self.user_repository.get_by_enterprise_id(enterprise_id)
        staff = [
            u
            for u in users
            if u.get("role") in (UserRole.EMPLOYEE, UserRole.ADMIN, UserRole.OWNER)
        ]
        if not staff:
            return

        now = datetime.now(UTC)
        docs = [
            {
                "user_id": u["id"],
                "enterprise_id": enterprise_id,
                "type": NotificationType.NEW_TICKET.value,
                "conversation_id": conversation_id,
                "preview_text": preview_text,
                "is_read": False,
                "created_at": now,
            }
            for u in staff
        ]
        created = await self.repository.create_many(docs)
        for doc in created:
            # One document per staff member, each delivered only to its own
            # recipient. Broadcasting these enterprise-wide gave every agent N
            # copies for N staff and leaked the message preview to people who
            # are not on the conversation.
            await user_events_manager.broadcast(
                {
                    "type": "notification",
                    "notification": self._to_response(doc).model_dump(mode="json"),
                },
                doc["user_id"],
            )

    async def notify_user(
        self,
        user_id: str,
        enterprise_id: str,
        notification_type: NotificationType,
        conversation_id: str,
        preview_text: str,
    ) -> None:
        now = datetime.now(UTC)
        doc = {
            "user_id": user_id,
            "enterprise_id": enterprise_id,
            "type": notification_type.value,
            "conversation_id": conversation_id,
            "preview_text": preview_text,
            "is_read": False,
            "created_at": now,
        }
        created = await self.repository.create(doc)
        await user_events_manager.broadcast(
            {
                "type": "notification",
                "notification": self._to_response(created).model_dump(mode="json"),
            },
            user_id,
        )

    async def list_for_user(
        self, user_id: str, page: int = 1, page_size: int = 50
    ) -> NotificationListResponse:
        skip = (page - 1) * page_size
        docs, total = await self.repository.get_for_user(
            user_id=user_id, skip=skip, limit=page_size
        )
        unread_count = await self.repository.count_unread(user_id)
        return NotificationListResponse(
            items=[self._to_response(d) for d in docs],
            total=total,
            unread_count=unread_count,
        )

    async def mark_all_read(self, user_id: str) -> None:
        await self.repository.mark_all_read(user_id)

    async def clear_all(self, user_id: str) -> None:
        await self.repository.delete_all_for_user(user_id)

    def _to_response(self, data: dict) -> NotificationResponse:
        return NotificationResponse(
            id=data["id"],
            user_id=data["user_id"],
            enterprise_id=data["enterprise_id"],
            type=NotificationType(data["type"]),
            conversation_id=data["conversation_id"],
            preview_text=data["preview_text"],
            is_read=data["is_read"],
            created_at=data["created_at"],
        )
