from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel


class NotificationType(StrEnum):
    NEW_TICKET = "new_ticket"
    NEW_MESSAGE = "new_message"
    ASSIGNED = "assigned"


class NotificationResponse(BaseModel):
    id: str
    user_id: str
    enterprise_id: str
    type: NotificationType
    conversation_id: str
    preview_text: str
    is_read: bool
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: list[NotificationResponse]
    total: int
    unread_count: int
