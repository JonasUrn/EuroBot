from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class ConsentType(StrEnum):
    """
    The kinds of processing that genuinely run on consent.

    Core chat is not here on purpose. Answering a support question the user
    themselves opened runs on Art. 6(1)(b)/(f), and consent must be freely
    withdrawable -- withdrawing it would have to break the service the user
    asked for, which is exactly the situation the EDPB says not to model as
    consent. What is required there is the Art. 13 notice, which is a frontend
    concern, not a record.

    What is left is storage that outlives the session. Keeping a resume
    credential in the browser so a conversation can be picked up days later is
    the ePrivacy-equivalent of a cookie, and the user can decline it without
    losing the chat itself.
    """

    CHAT_HISTORY_PERSISTENCE = "chat_history_persistence"


class ConsentRecord(BaseModel):
    """
    One consent decision.

    `extra="forbid"` for the same reason the audit log forbids extras: a
    consent record is evidence about processing, not a place to accumulate
    data about the person. Every field below is an identifier, a version
    string or a timestamp.
    """

    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    user_id: str
    enterprise_id: str
    consent_type: ConsentType
    policy_version: str
    consent_given_at: datetime
    withdrawn_at: datetime | None = None
    # TTL anchor. Named `created_at` because the shared TTL index builder in
    # infrastructure/indexes.py keys every collection on that field.
    created_at: datetime


class ConsentResponse(BaseModel):
    id: str
    consent_type: ConsentType
    policy_version: str
    consent_given_at: datetime
    withdrawn_at: datetime | None


class ConsentCreate(BaseModel):
    consent_type: ConsentType
