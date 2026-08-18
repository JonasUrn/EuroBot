from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"
    EMPLOYEE = "employee"


class AssistantResponseType(StrEnum):
    ANSWERED = "answered"
    NEUTRAL = "neutral"
    NOT_ANSWERED = "not_answered"


class AnswerType(StrEnum):
    ANSWER = "answer"
    HANDOFF_PROPOSAL = "handoff_proposal"
    # Directives emitted by the in-chat rights commands. They carry no data
    # themselves -- the client acts on them by calling the authenticated
    # /users/me endpoints, so the export and erasure logic keeps exactly one
    # entry point, one authorization check and one audit record.
    DATA_EXPORT_OFFER = "data_export_offer"
    DATA_ERASURE_OFFER = "data_erasure_offer"


class SourceType(StrEnum):
    DOCUMENT = "document"
    KNOWLEDGE = "knowledge"


class SourceReference(BaseModel):
    document_id: str
    source_id: str | None = None
    source_type: SourceType = SourceType.DOCUMENT
    filename: str
    display_name: str | None = None
    content_type: str | None = None
    conversation_id: str | None = None
    snippet: str | None = None
    highlight_text: str | None = None
    highlight_texts: list[str] = Field(default_factory=list)


class ChatMessageCreate(BaseModel):
    content: str


class ChatMessageResponse(BaseModel):
    id: str
    conversation_id: str
    enterprise_id: str
    role: MessageRole
    content: str
    response_type: AssistantResponseType | None = None
    answer_type: AnswerType | None = None
    total_tokens: int | None = None
    model_provider: str | None = None
    model_name: str | None = None
    # AI Act Art. 50(2), applicable from 2 Dec 2026. Machine-readable marking,
    # not statistical watermarking. Defaults False so messages stored before
    # Task F3 read back as human-authored rather than as an unknown -- a missing
    # marker must never be mistaken for a positive one.
    ai_generated: bool = False
    sources: list[SourceReference] = Field(default_factory=list)
    created_at: datetime


class ChatHistoryResponse(BaseModel):
    messages: list[ChatMessageResponse]
    total: int
    page: int
    page_size: int
    has_more: bool


class StreamingChunk(BaseModel):
    content: str
    done: bool = False
    response_type: AssistantResponseType | None = None
    answer_type: AnswerType | None = None
    total_tokens: int | None = None
    model_provider: str | None = None
    model_name: str | None = None
    ai_generated: bool = False
    sources: list[SourceReference] = Field(default_factory=list)
