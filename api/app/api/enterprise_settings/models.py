import re
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator

_HTTPS_ORIGIN_RE = re.compile(
    r"^https://[a-zA-Z0-9]([a-zA-Z0-9\-\.]*[a-zA-Z0-9])?(:[0-9]{1,5})?$"
)


class PlanType(StrEnum):
    TRIAL = "trial"


class DefaultLanguage(StrEnum):
    ENGLISH = "english"
    LITHUANIAN = "lithuanian"


class OrgSettingsResponse(BaseModel):
    id: str
    enterprise_id: str
    title: str
    default_language: DefaultLanguage = DefaultLanguage.ENGLISH
    plan_type: PlanType = PlanType.TRIAL
    usage_embedding_cost: float = 0
    usage_reply_cost: float = 0
    storage_used_bytes: int = 0
    privacy_accepted_at: str | None = None
    privacy_version: str | None = None
    allowed_origins: list[str] = []
    logo: str | None = None
    allow_anonymous_reference_docs: bool = False
    allow_logged_in_reference_docs: bool = False
    allow_reference_highlights: bool = False


class PrivacyPostureResponse(BaseModel):
    """
    The compliance facts a customer needs in order to write their own privacy
    policy and answer their own customers' questions.

    Read from live server configuration rather than restated in the UI, so the
    numbers shown can never drift from the TTL indexes that actually enforce
    them. Everything here is EuroBot's own posture -- no personal data.
    """

    policy_version: str
    retention_messages_days: int
    retention_conversations_days: int
    retention_notifications_days: int
    retention_pii_token_map_hours: int
    pii_masking_enabled: bool
    model_provider: str
    embedding_provider: str
    ai_marking_method: str


class OrgSettingsPublicResponse(BaseModel):
    enterprise_id: str
    title: str
    logo: str | None = None
    default_language: DefaultLanguage = DefaultLanguage.ENGLISH


class OrgSettingsPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=100)
    logo: str | None = None
    default_language: DefaultLanguage | None = None
    allow_anonymous_reference_docs: bool | None = None
    allow_logged_in_reference_docs: bool | None = None
    allow_reference_highlights: bool | None = None


class WidgetOriginsRequest(BaseModel):
    origins: list[str] = Field(default=[], max_length=5)

    @field_validator("origins")
    @classmethod
    def validate_origins(cls, v: list[str]) -> list[str]:
        result = []
        for raw in v:
            origin = raw.strip().rstrip("/")
            if not _HTTPS_ORIGIN_RE.match(origin):
                raise ValueError(
                    f"Invalid origin '{origin}'. Must be https://hostname[:port] with no path."
                )
            result.append(origin)
        return list(dict.fromkeys(result))


class UsageSummaryResponse(BaseModel):
    plan_type: PlanType
    usage_embedding_cost: float
    usage_reply_cost: float
    total_cost: float
    embedding_limit: float
    reply_limit: float
    storage_used_bytes: int
    storage_limit_bytes: int | None
    is_embedding_limit_reached: bool
    is_reply_limit_reached: bool
    is_storage_limit_reached: bool
    contact_email: str
