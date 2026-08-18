from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends

from app.api.audit.models import (
    AuditAction,
    AuditResourceType,
    actor_type_for_role,
)
from app.api.audit.service import AuditService
from app.api.auth.browser_session_repository import BrowserSessionRepository
from app.api.consent.models import ConsentRecord, ConsentResponse, ConsentType
from app.api.consent.repository import ConsentRepository
from app.config import config


class ConsentService:
    """
    Records and withdraws the consents in `ConsentType`.

    The record is evidence, not a switch: withdrawing has to stop the actual
    processing as well as stamp the row, otherwise the endpoint is a no-op
    toggle that reads as compliant and is not.
    """

    def __init__(
        self,
        repository: Annotated[ConsentRepository, Depends()],
        browser_sessions: Annotated[BrowserSessionRepository, Depends()],
        audit: Annotated[AuditService, Depends()],
    ):
        self.repository = repository
        self.browser_sessions = browser_sessions
        self.audit = audit

    async def give(
        self,
        *,
        user_id: str,
        enterprise_id: str,
        user_role: str,
        consent_type: ConsentType,
    ) -> ConsentResponse:
        existing = await self.repository.get_active(
            user_id=user_id, consent_type=str(consent_type)
        )
        # Re-consenting under the same policy version is the widget replaying
        # its own state, not a new decision. A new version is a new decision.
        if existing and existing["policy_version"] == config["privacy_policy_version"]:
            return self._to_response(existing)

        now = datetime.now(UTC)
        record = ConsentRecord(
            user_id=user_id,
            enterprise_id=enterprise_id,
            consent_type=consent_type,
            policy_version=config["privacy_policy_version"],
            consent_given_at=now,
            withdrawn_at=None,
            created_at=now,
        )
        created = await self.repository.insert(record)

        await self.audit.record_safe(
            action=AuditAction.CONSENT_GIVEN,
            resource_type=AuditResourceType.CONSENT,
            actor_id=user_id,
            actor_type=actor_type_for_role(user_role),
            resource_id=str(consent_type),
            enterprise_id=enterprise_id,
        )
        return self._to_response(created)

    async def withdraw(
        self,
        *,
        user_id: str,
        enterprise_id: str,
        user_role: str,
        consent_type: ConsentType,
    ) -> None:
        """
        Stop the processing first, then record that it stopped.

        The order is deliberate. If the revoke fails the exception propagates
        and no record claims a withdrawal that did not happen; if the audit
        write fails afterwards, the processing has still genuinely stopped.
        """
        if consent_type == ConsentType.CHAT_HISTORY_PERSISTENCE:
            await self.browser_sessions.revoke_all_for_user(user_id=user_id)

        await self.repository.withdraw(user_id=user_id, consent_type=str(consent_type))

        await self.audit.record_safe(
            action=AuditAction.CONSENT_WITHDRAWN,
            resource_type=AuditResourceType.CONSENT,
            actor_id=user_id,
            actor_type=actor_type_for_role(user_role),
            resource_id=str(consent_type),
            enterprise_id=enterprise_id,
        )

    async def list_for_user(self, user_id: str) -> list[ConsentResponse]:
        rows = await self.repository.list_for_user(user_id)
        return [self._to_response(row) for row in rows]

    def _to_response(self, data: dict) -> ConsentResponse:
        return ConsentResponse(
            id=data["id"],
            consent_type=ConsentType(data["consent_type"]),
            policy_version=data["policy_version"],
            consent_given_at=data["consent_given_at"],
            withdrawn_at=data.get("withdrawn_at"),
        )
