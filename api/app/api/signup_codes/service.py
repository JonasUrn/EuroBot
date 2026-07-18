import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, HTTPException

from app.api.signup_codes.models import (
    SignupCodeResponse,
    SignupCodeWithRawResponse,
)
from app.api.signup_codes.repository import SignupCodeRepository
from app.config import config

INVALID_CODE_MESSAGE = "Invalid or expired signup code"


def _hash_code(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


class SignupCodeService:
    def __init__(
        self,
        repository: Annotated[SignupCodeRepository, Depends()],
    ):
        self.repository = repository
        self.ttl_days = int(config["signup_code_ttl_days"])

    async def create(
        self,
        *,
        created_by_email: str,
        notes: str | None,
        max_active_companies_override: bool,
    ) -> SignupCodeWithRawResponse:
        raw_code = secrets.token_urlsafe(24)
        now = datetime.now(UTC)
        expires_at = now + timedelta(days=self.ttl_days)
        doc = {
            "code_hash": _hash_code(raw_code),
            "code_prefix": raw_code[:6],
            "created_at": now,
            "created_by_email": created_by_email,
            "expires_at": expires_at,
            "used_at": None,
            "used_for_enterprise_id": None,
            "used_for_email": None,
            "notes": notes,
            "max_active_companies_override": max_active_companies_override,
        }
        result = await self.repository.create(doc)
        return SignupCodeWithRawResponse(
            id=result["id"],
            code=raw_code,
            code_prefix=result["code_prefix"],
            created_at=result["created_at"],
            created_by_email=result["created_by_email"],
            expires_at=result["expires_at"],
            used_at=None,
            used_for_enterprise_id=None,
            used_for_email=None,
            notes=result["notes"],
            max_active_companies_override=result["max_active_companies_override"],
        )

    async def list_codes(self, status: str = "all") -> list[SignupCodeResponse]:
        results = await self.repository.list_all(status=status)
        return [self._to_response(r) for r in results]

    async def revoke(self, code_id: str) -> None:
        ok = await self.repository.revoke(code_id)
        if not ok:
            raise HTTPException(
                status_code=404, detail="Signup code not found or already used"
            )

    async def consume(self, *, raw_code: str, admin_email: str) -> dict:
        code_hash = _hash_code(raw_code.strip())
        record = await self.repository.get_by_hash(code_hash)
        if not record:
            raise HTTPException(status_code=400, detail=INVALID_CODE_MESSAGE)
        if record.get("used_at") is not None:
            raise HTTPException(status_code=400, detail=INVALID_CODE_MESSAGE)

        expires_at = record["expires_at"]
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        if expires_at < datetime.now(UTC):
            raise HTTPException(status_code=400, detail=INVALID_CODE_MESSAGE)

        marked = await self.repository.mark_used_conditional(
            code_id=record["id"], used_for_email=admin_email
        )
        if not marked:
            raise HTTPException(status_code=400, detail=INVALID_CODE_MESSAGE)
        return marked

    async def restore(self, code_id: str) -> None:
        await self.repository.restore(code_id)

    async def finalize(self, code_id: str, enterprise_id: str) -> None:
        await self.repository.finalize(code_id, enterprise_id)

    def _to_response(self, data: dict) -> SignupCodeResponse:
        return SignupCodeResponse(
            id=data["id"],
            code_prefix=data["code_prefix"],
            created_at=data["created_at"],
            created_by_email=data["created_by_email"],
            expires_at=data["expires_at"],
            used_at=data.get("used_at"),
            used_for_enterprise_id=data.get("used_for_enterprise_id"),
            used_for_email=data.get("used_for_email"),
            notes=data.get("notes"),
            max_active_companies_override=data.get(
                "max_active_companies_override", False
            ),
        )
