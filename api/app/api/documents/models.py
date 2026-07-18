from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel


class DocumentContentType(StrEnum):
    PDF = "application/pdf"
    DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    TXT = "text/plain"


class DocumentUploadResponse(BaseModel):
    id: str
    enterprise_id: str
    enterprise_level: bool
    internal_use_only: bool = False
    project: str
    user_id: str
    filename: str
    content_type: str
    file_size: int
    uploaded_at: datetime


class DocumentViewResponse(BaseModel):
    id: str
    enterprise_id: str
    enterprise_level: bool
    internal_use_only: bool = False
    project: str
    user_id: str
    filename: str
    content_type: str
    file_size: int
    text_content: str
    file_data: str
    uploaded_at: datetime


class DocumentExcerptResponse(BaseModel):
    id: str
    enterprise_id: str
    enterprise_level: bool
    internal_use_only: bool = False
    project: str
    user_id: str
    filename: str
    content_type: str
    file_size: int
    text_content: str
    uploaded_at: datetime


class DocumentListResponse(BaseModel):
    documents: list[DocumentUploadResponse]
    total: int
    page: int
    page_size: int
    has_more: bool
