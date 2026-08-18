import re
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator, model_validator

from app.api.infrastructure.languages import (
    DEFAULT_LANGUAGE_CODE,
    normalize_language,
    supported_language_codes,
)

_HTTPS_ORIGIN_RE = re.compile(
    r"^https://[a-zA-Z0-9]([a-zA-Z0-9\-\.]*[a-zA-Z0-9])?(:[0-9]{1,5})?$"
)


MAX_ENABLED_LANGUAGES = 10
MAX_FALLBACK_MESSAGE_LENGTH = 1000


class PlanType(StrEnum):
    TRIAL = "trial"


class EscalationMode(StrEnum):
    """What happens when the assistant cannot answer.

    An enum rather than a boolean so a future deferred-ticket or
    email-capture mode slots in without a migration. `HUMAN_HANDOFF` is the
    default because it is today's behaviour.
    """

    HUMAN_HANDOFF = "human_handoff"
    AI_ONLY = "ai_only"


def _validate_language_code(value: str) -> str:
    """A single registry-validated BCP-47 code.

    Legacy `"english"` / `"lithuanian"` documents are normalised rather than
    rejected -- this validator runs on the read path too, and there is no
    migration script (see `infrastructure/languages.py`).
    """
    candidate = normalize_language(value, fallback="")
    if not candidate:
        raise ValueError(
            f"Unsupported language '{value}'. "
            f"Supported: {', '.join(supported_language_codes())}"
        )
    return candidate


def _validate_enabled_languages(value: list[str]) -> list[str]:
    if not value:
        raise ValueError("At least one language must be enabled")
    if len(value) > MAX_ENABLED_LANGUAGES:
        raise ValueError(f"At most {MAX_ENABLED_LANGUAGES} languages can be enabled")
    normalized = [_validate_language_code(code) for code in value]
    # Order-preserving dedupe: the picker renders in this order.
    return list(dict.fromkeys(normalized))


class OrgSettingsResponse(BaseModel):
    id: str
    enterprise_id: str
    title: str
    default_language: str = DEFAULT_LANGUAGE_CODE
    enabled_languages: list[str] = [DEFAULT_LANGUAGE_CODE]
    escalation_mode: EscalationMode = EscalationMode.HUMAN_HANDOFF
    # Keyed by BCP-47 code. What the assistant says instead of proposing a
    # handoff when the org runs AI-only.
    fallback_messages: dict[str, str] = {}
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
    # Both language fields are public because the widget bootstraps from this
    # call alone: it needs the default to seed a conversation and the enabled
    # list to decide whether to render a picker at all (D12 -- no picker for a
    # single-language install).
    default_language: str = DEFAULT_LANGUAGE_CODE
    enabled_languages: list[str] = [DEFAULT_LANGUAGE_CODE]
    # The widget needs this to know whether to render any human affordance at
    # all. The fallback messages themselves are not public -- they arrive as
    # ordinary assistant messages when they are actually needed.
    escalation_mode: EscalationMode = EscalationMode.HUMAN_HANDOFF


class OrgSettingsPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=100)
    logo: str | None = None
    default_language: str | None = None
    enabled_languages: list[str] | None = None
    escalation_mode: EscalationMode | None = None
    fallback_messages: dict[str, str] | None = None
    allow_anonymous_reference_docs: bool | None = None
    allow_logged_in_reference_docs: bool | None = None
    allow_reference_highlights: bool | None = None

    @field_validator("default_language")
    @classmethod
    def validate_default_language(cls, v: str | None) -> str | None:
        return None if v is None else _validate_language_code(v)

    @field_validator("enabled_languages")
    @classmethod
    def validate_enabled_languages(cls, v: list[str] | None) -> list[str] | None:
        return None if v is None else _validate_enabled_languages(v)

    @field_validator("fallback_messages")
    @classmethod
    def validate_fallback_messages(
        cls, v: dict[str, str] | None
    ) -> dict[str, str] | None:
        if v is None:
            return None
        normalized: dict[str, str] = {}
        for code, message in v.items():
            text = (message or "").strip()
            if len(text) > MAX_FALLBACK_MESSAGE_LENGTH:
                raise ValueError(
                    f"Fallback message for '{code}' exceeds "
                    f"{MAX_FALLBACK_MESSAGE_LENGTH} characters"
                )
            normalized[_validate_language_code(code)] = text
        return normalized

    @model_validator(mode="after")
    def validate_default_is_enabled(self) -> "OrgSettingsPatch":
        """
        Reject a default that is not in the list being set alongside it.

        Only checkable here when both arrive in the same patch; a patch that
        sets one and not the other is resolved against the stored document in
        `OrgSettingsService.update_settings`, which is where the full invariant
        lives.
        """
        if (
            self.default_language is not None
            and self.enabled_languages is not None
            and self.default_language not in self.enabled_languages
        ):
            raise ValueError("default_language must be one of enabled_languages")
        return self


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
