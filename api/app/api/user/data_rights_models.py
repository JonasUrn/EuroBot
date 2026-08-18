from datetime import datetime

from pydantic import BaseModel


class ExportedMessage(BaseModel):
    role: str
    content: str
    created_at: datetime
    # Art. 50(2) groundwork: an exported transcript has to say which turns a
    # machine produced. Task F3 extends this to the stored messages themselves.
    ai_generated: bool


class ExportedConversation(BaseModel):
    id: str
    title: str | None
    status: str
    mode: str
    created_at: datetime
    messages: list[ExportedMessage]


class ExportedConsent(BaseModel):
    consent_type: str
    policy_version: str
    consent_given_at: datetime
    withdrawn_at: datetime | None


class ExportedNotification(BaseModel):
    notification_type: str
    conversation_id: str | None
    preview_text: str | None
    created_at: datetime


class ExportedProfile(BaseModel):
    id: str
    email: str | None
    role: str
    enterprise_id: str | None
    created_at: datetime
    privacy_accepted_at: datetime | None
    privacy_version: str | None


class DataExport(BaseModel):
    """
    An Art. 20 "structured, commonly used, machine-readable" response.

    Assembled and returned inline rather than written somewhere and linked:
    a stored export is a second copy of everything the person's file contains,
    which would need its own encryption, its own retention window and its own
    access control. Returning it under the caller's existing token creates no
    new artifact to protect.
    """

    generated_at: datetime
    policy_version: str
    profile: ExportedProfile
    conversations: list[ExportedConversation]
    consents: list[ExportedConsent]
    notifications: list[ExportedNotification]


class ErasureTokenResponse(BaseModel):
    confirmation_token: str
    expires_at: datetime


class ErasureRequest(BaseModel):
    confirmation_token: str


class ErasureResponse(BaseModel):
    # Collection name -> documents removed. Counts only, mirroring the shape
    # the enterprise cascade delete reports and the audit tombstone stores.
    deleted: dict[str, int]
