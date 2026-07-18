from datetime import datetime

from pydantic import BaseModel


class ConversationKnowledgeCreate(BaseModel):
    conversation_id: str


class ConversationKnowledgeResponse(BaseModel):
    id: str
    enterprise_id: str
    conversation_id: str
    summary_markdown: str
    created_by_id: str
    created_by_email: str
    created_at: datetime


class ConversationKnowledgeListResponse(BaseModel):
    items: list[ConversationKnowledgeResponse]
    total: int
    page: int
    page_size: int
