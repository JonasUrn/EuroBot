import logging
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException

from app.api.enterprise_settings.models import (
    DefaultLanguage,
    OrgSettingsPatch,
    OrgSettingsPublicResponse,
    OrgSettingsResponse,
    PlanType,
    UsageSummaryResponse,
    WidgetOriginsRequest,
)
from app.api.enterprise_settings.repository import OrgSettingsRepository
from app.api.infrastructure.cost_calculator import (
    BYOK_STORAGE_LIMIT_BYTES,
    TRIAL_EMBEDDING_LIMIT_USD,
    TRIAL_REPLY_LIMIT_USD,
)
from app.api.infrastructure.security import EncryptionService, get_encryption_service
from app.api.user.models import UserRole
from app.config import config

logger = logging.getLogger(__name__)


class OrgSettingsService:
    def __init__(
        self,
        repository: Annotated[OrgSettingsRepository, Depends()],
        encryption: Annotated[EncryptionService, Depends(get_encryption_service)],
    ):
        self.repository = repository
        self.encryption = encryption

    async def list_all(self) -> list[OrgSettingsPublicResponse]:
        results = await self.repository.get_all()
        return [
            OrgSettingsPublicResponse(
                enterprise_id=r["enterprise_id"],
                title=r["title"],
                logo=r.get("logo"),
            )
            for r in results
        ]

    async def create(
        self,
        enterprise_id: str,
        title: str,
        plan_type: PlanType = PlanType.TRIAL,
        encrypted_openai_api_key: str | None = None,
        privacy_accepted_at: str | None = None,
        privacy_version: str | None = None,
    ) -> OrgSettingsResponse:
        existing = await self.repository.get_by_enterprise_id(enterprise_id)
        if existing:
            raise HTTPException(
                status_code=409, detail="Organization settings already exist"
            )
        key_fields = {}
        if plan_type == PlanType.BYOK:
            if not encrypted_openai_api_key:
                raise HTTPException(
                    status_code=400, detail="OpenAI API key is required for BYOK plan"
                )
            key_fields = self._prepare_key_fields(encrypted_openai_api_key)

        doc = {
            "enterprise_id": enterprise_id,
            "title": title,
            "default_language": DefaultLanguage.ENGLISH.value,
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
            **key_fields,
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
            update_doc["default_language"] = patch.default_language.value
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

    async def set_openai_key(
        self, enterprise_id: str, encrypted_openai_api_key: str
    ) -> OrgSettingsResponse:
        existing = await self.repository.get_by_enterprise_id(enterprise_id)
        if not existing:
            raise HTTPException(
                status_code=404, detail="Organization settings not found"
            )
        updated = await self.repository.update(
            existing["id"], self._prepare_key_fields(encrypted_openai_api_key)
        )
        return self._to_response(updated)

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

    async def delete_openai_key(self, enterprise_id: str) -> OrgSettingsResponse:
        existing = await self.repository.get_by_enterprise_id(enterprise_id)
        if not existing:
            raise HTTPException(
                status_code=404, detail="Organization settings not found"
            )
        updated = await self.repository.update(
            existing["id"],
            {
                "openai_key_encrypted": None,
                "openai_key_hash": None,
            },
        )
        return self._to_response(updated)

    async def get_decrypted_openai_key(self, enterprise_id: str) -> str | None:
        existing = await self.repository.get_by_enterprise_id(enterprise_id)
        if not existing or not existing.get("openai_key_encrypted"):
            return None
        try:
            return self.encryption.decrypt_at_rest(existing["openai_key_encrypted"])
        except Exception:
            logger.warning(
                "Failed to decrypt openai_key for enterprise_id=%s, falling back to config key",
                enterprise_id,
            )
            return None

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
        if self._plan_type(existing) == PlanType.BYOK:
            current = int(existing.get("storage_used_bytes", 0))
            if current + additional_bytes > BYOK_STORAGE_LIMIT_BYTES:
                raise HTTPException(
                    status_code=402,
                    detail="The 40MB demo storage limit has been reached.",
                )

    def _prepare_key_fields(self, encrypted_openai_api_key: str) -> dict:
        api_key = self.encryption.decrypt_from_client(encrypted_openai_api_key)
        return {
            "openai_key_encrypted": self.encryption.encrypt_at_rest(api_key),
            "openai_key_hash": self.encryption.hash_secret(api_key),
        }

    def _plan_type(self, data: dict) -> PlanType:
        return PlanType(data.get("plan_type", PlanType.TRIAL.value))

    def _to_usage_summary(self, data: dict) -> UsageSummaryResponse:
        plan_type = self._plan_type(data)
        embedding_cost = float(data.get("usage_embedding_cost", 0.0))
        reply_cost = float(data.get("usage_reply_cost", 0.0))
        storage_used = int(data.get("storage_used_bytes", 0))
        storage_limit = BYOK_STORAGE_LIMIT_BYTES if plan_type == PlanType.BYOK else None
        return UsageSummaryResponse(
            plan_type=plan_type,
            usage_embedding_cost=embedding_cost,
            usage_reply_cost=reply_cost,
            total_cost=embedding_cost + reply_cost,
            embedding_limit=TRIAL_EMBEDDING_LIMIT_USD,
            reply_limit=TRIAL_REPLY_LIMIT_USD,
            storage_used_bytes=storage_used,
            storage_limit_bytes=storage_limit,
            is_embedding_limit_reached=embedding_cost >= TRIAL_EMBEDDING_LIMIT_USD,
            is_reply_limit_reached=reply_cost >= TRIAL_REPLY_LIMIT_USD,
            is_storage_limit_reached=(
                storage_limit is not None and storage_used >= storage_limit
            ),
            has_openai_key=bool(data.get("openai_key_encrypted")),
            contact_email=config["contact_email"],
        )

    def _to_response(self, data: dict) -> OrgSettingsResponse:
        return OrgSettingsResponse(
            id=data["id"],
            enterprise_id=data["enterprise_id"],
            title=data["title"],
            default_language=DefaultLanguage(
                data.get("default_language", DefaultLanguage.ENGLISH.value)
            ),
            plan_type=self._plan_type(data),
            usage_embedding_cost=float(data.get("usage_embedding_cost", 0.0)),
            usage_reply_cost=float(data.get("usage_reply_cost", 0.0)),
            storage_used_bytes=int(data.get("storage_used_bytes", 0)),
            has_openai_key=bool(data.get("openai_key_encrypted")),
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


def _serialize_dt(value) -> str | None:
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat()
    return value
