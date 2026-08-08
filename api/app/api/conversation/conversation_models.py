from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel


class ConversationStatus(StrEnum):
    BOT = "bot"
    OPEN = "open"
    EMPLOYEE = "employee"
    CLOSED = "closed"


class ConversationMode(StrEnum):
    CUSTOMER = "customer"
    INTERNAL = "internal"


class ConversationScope(StrEnum):
    """Assignment scope for the org inbox.

    MINE and MINE_OR_UNASSIGNED are what an agent can act on; ALL shows
    everything in the organisation and is restricted to admins and owners.
    """

    MINE = "mine"
    MINE_OR_UNASSIGNED = "mine_or_unassigned"
    ALL = "all"


class ConversationCreate(BaseModel):
    enterprise_id: str | None = None
    mode: ConversationMode = ConversationMode.CUSTOMER


class ConversationUpdate(BaseModel):
    title: str | None = None


class ConversationResponse(BaseModel):
    id: str
    user_id: str
    enterprise_id: str
    mode: ConversationMode = ConversationMode.CUSTOMER
    creator_email: str | None = None
    title: str | None
    status: ConversationStatus
    assigned_employee_id: str | None = None
    assigned_employee_email: str | None = None
    created_at: datetime
    updated_at: datetime
    last_user_message_at: datetime | None = None


class ConversationSummaryResponse(ConversationResponse):
    last_message_preview: str | None = None
    last_message_at: datetime | None = None


class ConversationListResponse(BaseModel):
    conversations: list[ConversationSummaryResponse]
    total: int
    page: int
    page_size: int
    has_more: bool


class AssignToRequest(BaseModel):
    employee_id: str
