import logging
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException

from app.api.enterprise_settings.models import (
    EscalationMode,
    OrgSettingsPatch,
    OrgSettingsPublicResponse,
    OrgSettingsResponse,
    PlanType,
    UsageSummaryResponse,
    WidgetOriginsRequest,
)
from app.api.enterprise_settings.repository import OrgSettingsRepository
from app.api.infrastructure.cost_calculator import (
    TRIAL_EMBEDDING_LIMIT_USD,
    TRIAL_REPLY_LIMIT_USD,
)
from app.api.infrastructure.languages import (
    DEFAULT_LANGUAGE_CODE,
    normalize_language,
)
from app.api.user.models import UserRole
from app.config import config

logger = logging.getLogger(__name__)


class OrgSettingsService:
    def __init__(
        self,
        repository: Annotated[OrgSettingsRepository, Depends()],
    ):
        self.repository = repository

    async def list_all(self) -> list[OrgSettingsPublicResponse]:
        results = await self.repository.get_all()
        return [
            OrgSettingsPublicResponse(
                enterprise_id=r["enterprise_id"],
                title=r["title"],
                logo=r.get("logo"),
                default_language=_read_default_language(r),
                enabled_languages=_read_enabled_languages(r),
                escalation_mode=_read_escalation_mode(r),
            )
            for r in results
        ]

    async def create(
        self,
        enterprise_id: str,
        title: str,
        plan_type: PlanType = PlanType.TRIAL,
        privacy_accepted_at: str | None = None,
        privacy_version: str | None = None,
    ) -> OrgSettingsResponse:
        existing = await self.repository.get_by_enterprise_id(enterprise_id)
        if existing:
            raise HTTPException(
                status_code=409, detail="Organization settings already exist"
            )
        doc = {
            "enterprise_id": enterprise_id,
            "title": title,
            "default_language": DEFAULT_LANGUAGE_CODE,
            "enabled_languages": [DEFAULT_LANGUAGE_CODE],
            "escalation_mode": EscalationMode.HUMAN_HANDOFF.value,
            "fallback_messages": {},
            "logo": None,
            "allow_anonymous_reference_docs": False,
            "allow_logged_in_reference_docs": False,
            "allow_reference_highlights": False,
            "plan_type": plan_type.value,
            "usage_embedding_cost": 0.0,
            "usage_reply_cost": 0.0,
            "storage_used_bytes": 0,
            "privacy_accepted_at": privacy_accepted_at,
            "privacy_version": privacy_version,
        }
        result = await self.repository.create(doc)
        return self._to_response(result)

    async def get_by_enterprise_id(self, enterprise_id: str) -> OrgSettingsResponse:
        result = await self.repository.get_by_enterprise_id(enterprise_id)
        if not result:
            raise HTTPException(
                status_code=404, detail="Organization settings not found"
            )
        return self._to_response(result)

    async def update_settings(
        self, enterprise_id: str, patch: OrgSettingsPatch
    ) -> OrgSettingsResponse:
        existing = await self.repository.get_by_enterprise_id(enterprise_id)
        if not existing:
            raise HTTPException(
                status_code=404, detail="Organization settings not found"
            )
        update_doc = {}
        if patch.title is not None:
            update_doc["title"] = patch.title
        if patch.default_language is not None:
            update_doc["default_language"] = patch.default_language
        if patch.enabled_languages is not None:
            update_doc["enabled_languages"] = patch.enabled_languages
        if patch.escalation_mode is not None:
            update_doc["escalation_mode"] = patch.escalation_mode.value
        if patch.fallback_messages is not None:
            update_doc["fallback_messages"] = patch.fallback_messages
        if patch.logo is not None:
            update_doc["logo"] = patch.logo
        if patch.allow_anonymous_reference_docs is not None:
            update_doc["allow_anonymous_reference_docs"] = (
                patch.allow_anonymous_reference_docs
            )
        if patch.allow_logged_in_reference_docs is not None:
            update_doc["allow_logged_in_reference_docs"] = (
                patch.allow_logged_in_reference_docs
            )
        if patch.allow_reference_highlights is not None:
            update_doc["allow_reference_highlights"] = patch.allow_reference_highlights

        resulting_anonymous_access = update_doc.get(
            "allow_anonymous_reference_docs",
            existing.get("allow_anonymous_reference_docs", False),
        )
        resulting_logged_in_access = update_doc.get(
            "allow_logged_in_reference_docs",
            existing.get("allow_logged_in_reference_docs", False),
        )
        reference_settings_touched = any(
            key in update_doc
            for key in (
                "allow_anonymous_reference_docs",
                "allow_logged_in_reference_docs",
                "allow_reference_highlights",
            )
        )
        if (
            reference_settings_touched
            and not resulting_anonymous_access
            and not resulting_logged_in_access
        ):
            update_doc["allow_reference_highlights"] = False

        # The full default-in-enabled invariant, resolved against what the
        # document will actually hold after this patch. `OrgSettingsPatch`
        # can only check the case where both fields arrive together; narrowing
        # `enabled_languages` on its own is the case that would otherwise
        # strand the stored default outside the list.
        if "default_language" in update_doc or "enabled_languages" in update_doc:
            resulting_enabled = update_doc.get(
                "enabled_languages", _read_enabled_languages(existing)
            )
            resulting_default = update_doc.get(
                "default_language", _read_default_language(existing)
            )
            if resulting_default not in resulting_enabled:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Default language '{resulting_default}' is not in the "
                        f"enabled languages {resulting_enabled}"
                    ),
                )

        # D3, the compliance gate on AI-only mode. A dead end -- the bot
        # cannot answer and offers no route onward -- is made structurally
        # impossible rather than left to whoever fills in the settings form.
        #
        # Checked against the resulting document, not just the patch, so
        # enabling a new language while already in AI-only mode blocks the
        # save until its message is written. That is intended: the settings
        # screen puts the language list and the message fields together for
        # exactly this reason.
        resulting_mode = update_doc.get(
            "escalation_mode",
            existing.get("escalation_mode", EscalationMode.HUMAN_HANDOFF.value),
        )
        if resulting_mode == EscalationMode.AI_ONLY.value and (
            "escalation_mode" in update_doc
            or "fallback_messages" in update_doc
            or "enabled_languages" in update_doc
        ):
            resulting_messages = update_doc.get(
                "fallback_messages", existing.get("fallback_messages", {}) or {}
            )
            resulting_languages = update_doc.get(
                "enabled_languages", _read_enabled_languages(existing)
            )
            missing = [
                code
                for code in resulting_languages
                if not (resulting_messages.get(code) or "").strip()
            ]
            if missing:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "AI-only mode needs a fallback message for every "
                        f"enabled language. Missing: {', '.join(missing)}"
                    ),
                )

        if not update_doc:
            raise HTTPException(
                status_code=400, detail="At least one field must be provided"
            )
        updated = await self.repository.update(existing["id"], update_doc)
        return self._to_response(updated)

    async def can_role_view_reference_docs(
        self, enterprise_id: str, role: UserRole
    ) -> bool:
        existing = await self.repository.get_by_enterprise_id(enterprise_id)
        if not existing:
            raise HTTPException(
                status_code=404, detail="Organization settings not found"
            )
        if role == UserRole.ANONYMOUS:
            return bool(existing.get("allow_anonymous_reference_docs", False))
        return bool(existing.get("allow_logged_in_reference_docs", False))

    async def can_role_view_reference_highlights(
        self, enterprise_id: str, role: UserRole
    ) -> bool:
        existing = await self.repository.get_by_enterprise_id(enterprise_id)
        if not existing:
            raise HTTPException(
                status_code=404, detail="Organization settings not found"
            )
        if not bool(existing.get("allow_reference_highlights", False)):
            return False
        if role == UserRole.ANONYMOUS:
            return bool(existing.get("allow_anonymous_reference_docs", False))
        return bool(existing.get("allow_logged_in_reference_docs", False))

    async def set_widget_origins(
        self, enterprise_id: str, request: WidgetOriginsRequest
    ) -> OrgSettingsResponse:
        existing = await self.repository.get_by_enterprise_id(enterprise_id)
        if not existing:
            raise HTTPException(
                status_code=404, detail="Organization settings not found"
            )
        updated = await self.repository.update(
            existing["id"], {"allowed_origins": request.origins}
        )
        from app.api.infrastructure.cors import invalidate_cors_cache

        invalidate_cors_cache()
        return self._to_response(updated)

    async def add_usage_cost(
        self,
        enterprise_id: str,
        embedding_cost: float = 0.0,
        reply_cost: float = 0.0,
    ) -> None:
        increments = {}
        if embedding_cost:
            increments["usage_embedding_cost"] = embedding_cost
        if reply_cost:
            increments["usage_reply_cost"] = reply_cost
        if increments:
            await self.repository.increment_fields(enterprise_id, increments)

    async def add_storage_usage(self, enterprise_id: str, bytes_delta: int) -> None:
        if bytes_delta:
            await self.repository.increment_fields(
                enterprise_id, {"storage_used_bytes": bytes_delta}
            )

    async def get_usage_summary(self, enterprise_id: str) -> UsageSummaryResponse:
        existing = await self.repository.get_by_enterprise_id(enterprise_id)
        if not existing:
            raise HTTPException(
                status_code=404, detail="Organization settings not found"
            )
        return self._to_usage_summary(existing)

    async def ensure_can_embed(
        self, enterprise_id: str, additional_cost: float
    ) -> None:
        existing = await self.repository.get_by_enterprise_id(enterprise_id)
        if not existing:
            raise HTTPException(
                status_code=404, detail="Organization settings not found"
            )
        summary = self._to_usage_summary(existing)
        if (
            summary.plan_type == PlanType.TRIAL
            and (summary.usage_embedding_cost + additional_cost)
            >= TRIAL_EMBEDDING_LIMIT_USD
        ):
            raise HTTPException(
                status_code=402,
                detail=(
                    "The demo embedding credit has been used. "
                    f"Contact {config['contact_email']} to continue."
                ),
            )

    async def ensure_can_reply(self, enterprise_id: str) -> bool:
        existing = await self.repository.get_by_enterprise_id(enterprise_id)
        if not existing:
            raise HTTPException(
                status_code=404, detail="Organization settings not found"
            )
        summary = self._to_usage_summary(existing)
        return not (
            summary.plan_type == PlanType.TRIAL and summary.is_reply_limit_reached
        )

    async def ensure_storage_available(
        self, enterprise_id: str, additional_bytes: int
    ) -> None:
        existing = await self.repository.get_by_enterprise_id(enterprise_id)
        if not existing:
            raise HTTPException(
                status_code=404, detail="Organization settings not found"
            )

    def _plan_type(self, data: dict) -> PlanType:
        return PlanType(data.get("plan_type", PlanType.TRIAL.value))

    def _to_usage_summary(self, data: dict) -> UsageSummaryResponse:
        plan_type = self._plan_type(data)
        embedding_cost = float(data.get("usage_embedding_cost", 0.0))
        reply_cost = float(data.get("usage_reply_cost", 0.0))
        storage_used = int(data.get("storage_used_bytes", 0))
        return UsageSummaryResponse(
            plan_type=plan_type,
            usage_embedding_cost=embedding_cost,
            usage_reply_cost=reply_cost,
            total_cost=embedding_cost + reply_cost,
            embedding_limit=TRIAL_EMBEDDING_LIMIT_USD,
            reply_limit=TRIAL_REPLY_LIMIT_USD,
            storage_used_bytes=storage_used,
            storage_limit_bytes=None,
            is_embedding_limit_reached=embedding_cost >= TRIAL_EMBEDDING_LIMIT_USD,
            is_reply_limit_reached=reply_cost >= TRIAL_REPLY_LIMIT_USD,
            is_storage_limit_reached=False,
            contact_email=config["contact_email"],
        )

    def _to_response(self, data: dict) -> OrgSettingsResponse:
        return OrgSettingsResponse(
            id=data["id"],
            enterprise_id=data["enterprise_id"],
            title=data["title"],
            default_language=_read_default_language(data),
            enabled_languages=_read_enabled_languages(data),
            escalation_mode=_read_escalation_mode(data),
            fallback_messages=_read_fallback_messages(data),
            plan_type=self._plan_type(data),
            usage_embedding_cost=float(data.get("usage_embedding_cost", 0.0)),
            usage_reply_cost=float(data.get("usage_reply_cost", 0.0)),
            storage_used_bytes=int(data.get("storage_used_bytes", 0)),
            privacy_accepted_at=_serialize_dt(data.get("privacy_accepted_at")),
            privacy_version=data.get("privacy_version"),
            allowed_origins=data.get("allowed_origins", []),
            logo=data.get("logo"),
            allow_anonymous_reference_docs=bool(
                data.get("allow_anonymous_reference_docs", False)
            ),
            allow_logged_in_reference_docs=bool(
                data.get("allow_logged_in_reference_docs", False)
            ),
            allow_reference_highlights=(
                bool(data.get("allow_reference_highlights", False))
                and (
                    bool(data.get("allow_anonymous_reference_docs", False))
                    or bool(data.get("allow_logged_in_reference_docs", False))
                )
            ),
        )


def _read_escalation_mode(data: dict) -> EscalationMode:
    """Read-time default. An org created before this field existed behaves
    exactly as it did: it proposes a human handoff."""
    try:
        return EscalationMode(
            data.get("escalation_mode", EscalationMode.HUMAN_HANDOFF.value)
        )
    except ValueError:
        return EscalationMode.HUMAN_HANDOFF


def _read_fallback_messages(data: dict) -> dict[str, str]:
    stored = data.get("fallback_messages") or {}
    return {
        normalize_language(code): text
        for code, text in stored.items()
        if (text or "").strip()
    }


def _read_default_language(data: dict) -> str:
    """Read-time normalisation, the repo's established substitute for a
    migration: a document written as `"english"` reads back as `"en"`."""
    return normalize_language(data.get("default_language"))


def _read_enabled_languages(data: dict) -> list[str]:
    """
    Enabled languages, defaulting to the org's own default rather than to
    English.

    An org created before this field existed has exactly one working language --
    whatever `default_language` says -- so defaulting to `["en"]` would claim a
    Lithuanian-only install supports English, and defaulting to the full
    registry would enable languages nobody configured.
    """
    default = _read_default_language(data)
    stored = data.get("enabled_languages")
    if not stored:
        return [default]
    codes = list(dict.fromkeys(normalize_language(code) for code in stored))
    if default not in codes:
        codes.insert(0, default)
    return codes


def _serialize_dt(value) -> str | None:
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat()
    return value
