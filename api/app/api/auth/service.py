import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException

from app.api.audit.models import (
    AuditAction,
    AuditActorType,
    AuditResourceType,
    AuditStatus,
)
from app.api.audit.service import AuditService
from app.api.auth.browser_session_repository import BrowserSessionRepository
from app.api.auth.models import (
    BrowserSessionResponse,
    BrowserSessionResumeResponse,
    TokenPayload,
    TokenResponse,
)
from app.api.enterprise.models import EnterpriseCreate
from app.api.enterprise.service import EnterpriseService
from app.api.infrastructure.email_invites.service import EmailInviteService
from app.api.signup_codes.service import INVALID_CODE_MESSAGE, SignupCodeService
from app.api.user.models import UserCreate, UserResponse, UserRole, UserStatus
from app.api.user.service import UserService, verify_password
from app.config import config


class AuthService:
    def __init__(
        self,
        user_service: Annotated[UserService, Depends()],
        enterprise_service: Annotated[EnterpriseService, Depends()],
        signup_code_service: Annotated[SignupCodeService, Depends()],
        email_invite_service: Annotated[EmailInviteService, Depends()] = None,
        browser_session_repository: Annotated[
            BrowserSessionRepository, Depends()
        ] = None,
        audit: Annotated[AuditService, Depends()] = None,
    ):
        self.audit = audit
        self.user_service = user_service
        self.enterprise_service = enterprise_service
        self.signup_code_service = signup_code_service
        self.email_invite_service = email_invite_service
        self.browser_session_repository = browser_session_repository
        self._secret_key = config["jwt_secret_key"]
        self._algorithm = config["jwt_algorithm"]
        self._expiration_minutes = config["jwt_expiration_minutes"]

    def create_access_token(self, user: UserResponse) -> str:
        now = datetime.now(UTC)
        if user.role == UserRole.ANONYMOUS:
            expiration_minutes = config["jwt_anonymous_expiration_minutes"]
        else:
            expiration_minutes = self._expiration_minutes
        expire = now + timedelta(minutes=expiration_minutes)

        payload = {
            "sub": user.id,
            "email": user.email,
            "role": user.role.value,
            "enterprise_id": user.enterprise_id,
            "exp": int(expire.timestamp()),
            "iat": int(now.timestamp()),
        }

        return jwt.encode(payload, self._secret_key, algorithm=self._algorithm)

    def decode_token(self, token: str) -> TokenPayload:
        try:
            payload = jwt.decode(token, self._secret_key, algorithms=[self._algorithm])
            return TokenPayload(
                sub=payload["sub"],
                email=payload.get("email"),
                role=UserRole(payload["role"]),
                enterprise_id=payload.get("enterprise_id"),
                exp=payload["exp"],
                iat=payload["iat"],
            )
        except jwt.ExpiredSignatureError as e:
            raise HTTPException(status_code=401, detail="Token has expired") from e
        except jwt.InvalidTokenError as e:
            raise HTTPException(status_code=401, detail="Invalid token") from e

    async def _consume_signup_code(
        self, signup_code: str | None, admin_email: str
    ) -> tuple[str | None, bool]:
        """Returns (code_id, bypass_company_cap). Both are inert when the gate is off."""
        if not config["require_signup_code"]:
            return None, False

        if not signup_code or not signup_code.strip():
            raise HTTPException(status_code=400, detail=INVALID_CODE_MESSAGE)

        code_record = await self.signup_code_service.consume(
            raw_code=signup_code, admin_email=admin_email
        )
        return code_record["id"], bool(
            code_record.get("max_active_companies_override", False)
        )

    async def register(
        self,
        company_name: str,
        admin_email: str,
        admin_password: str,
        signup_code: str | None = None,
        privacy_accepted: bool = False,
    ) -> TokenResponse:
        code_id, bypass_company_cap = await self._consume_signup_code(
            signup_code, admin_email
        )

        enterprise_data = EnterpriseCreate(
            name=company_name,
            email=admin_email,
            password=admin_password,
            privacy_accepted=privacy_accepted,
        )

        try:
            enterprise = await self.enterprise_service.create(
                enterprise_data, bypass_company_cap=bypass_company_cap
            )
        except Exception:
            if code_id is not None:
                await self.signup_code_service.restore(code_id)
            raise

        user = await self.user_service.get_by_email(admin_email)
        if not user:
            if code_id is not None:
                await self.signup_code_service.restore(code_id)
            raise HTTPException(
                status_code=500,
                detail=(
                    "Account setup failed after company registration. "
                    "Please try again or contact support."
                ),
            )

        if code_id is not None:
            await self.signup_code_service.finalize(code_id, enterprise.id)

        token = self.create_access_token(user)
        return TokenResponse(access_token=token)

    async def register_customer(
        self, email: str, password: str, privacy_accepted: bool = False
    ) -> TokenResponse:
        if not privacy_accepted:
            raise HTTPException(
                status_code=400, detail="Privacy policy must be accepted"
            )

        existing = await self.user_service.get_by_email(email)
        if existing:
            raise HTTPException(status_code=409, detail="Email already exists")

        user_data = UserCreate(
            email=email,
            role=UserRole.USER,
            enterprise_id=None,
            password=password,
            privacy_accepted=True,
        )
        user = await self.user_service.create(user_data)
        token = self.create_access_token(user)
        return TokenResponse(access_token=token)

    async def login(self, email: str, password: str) -> TokenResponse:
        user_with_hash = await self.user_service.repository.get_by_email(email)

        if not user_with_hash:
            # No user id to attribute this to, and the attempted email is
            # personal data that must not enter the audit log. The record is
            # therefore an unattributed failure on the platform chain, which is
            # still what breach detection needs to spot a spike.
            await self._audit_login(None, None, AuditStatus.FAILURE)
            raise HTTPException(status_code=401, detail="Invalid email or password")

        user_id = user_with_hash.get("id")
        enterprise_id = user_with_hash.get("enterprise_id")

        if (
            user_with_hash.get("status", UserStatus.ACTIVE.value)
            != UserStatus.ACTIVE.value
        ):
            await self._audit_login(user_id, enterprise_id, AuditStatus.FAILURE)
            raise HTTPException(status_code=401, detail="Account is not active yet")

        if not user_with_hash.get("password_hash"):
            await self._audit_login(user_id, enterprise_id, AuditStatus.FAILURE)
            raise HTTPException(status_code=401, detail="Invalid email or password")

        if not verify_password(password, user_with_hash["password_hash"]):
            await self._audit_login(user_id, enterprise_id, AuditStatus.FAILURE)
            raise HTTPException(status_code=401, detail="Invalid email or password")

        user = await self.user_service.get_by_email(email)
        token = self.create_access_token(user)
        await self._audit_login(user.id, user.enterprise_id, AuditStatus.SUCCESS)
        return TokenResponse(access_token=token)

    async def _audit_login(
        self, user_id: str | None, enterprise_id: str | None, status: AuditStatus
    ) -> None:
        """
        `record_safe` throughout: an audit-log outage must never become an
        authentication outage. Failures are logged loudly instead.
        """
        if not self.audit:
            return
        await self.audit.record_safe(
            action=AuditAction.AUTH_LOGIN,
            resource_type=AuditResourceType.USER,
            actor_id=user_id,
            actor_type=AuditActorType.USER,
            resource_id=user_id,
            enterprise_id=enterprise_id,
            status=status,
        )

    async def forgot_password(self, email: str) -> None:
        if not self.email_invite_service:
            raise HTTPException(status_code=500, detail="Email service unavailable")
        user = await self.user_service.get_by_email(email)
        if not user:
            raise HTTPException(status_code=404, detail="Email does not exist")
        await self.email_invite_service.send_password_reset_email(email)

    async def reset_password(self, token: str, password: str) -> None:
        if not self.email_invite_service:
            raise HTTPException(status_code=500, detail="Email service unavailable")
        await self.email_invite_service.reset_password(token, password)

    async def create_anonymous_user(self, enterprise_id: str) -> TokenResponse:
        enterprise = await self.enterprise_service.get_by_id(enterprise_id)
        if not enterprise:
            raise HTTPException(status_code=404, detail="Enterprise not found")

        user_data = UserCreate(
            email=None,
            role=UserRole.ANONYMOUS,
            enterprise_id=enterprise_id,
            password=None,
        )
        user = await self.user_service.create(user_data)
        token = self.create_access_token(user)
        return TokenResponse(access_token=token)

    @staticmethod
    def _hash_browser_token(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def _new_browser_token(self) -> tuple[str, str]:
        raw_token = secrets.token_urlsafe(32)
        return raw_token, self._hash_browser_token(raw_token)

    def _browser_session_expiry(self) -> datetime:
        return datetime.now(UTC) + timedelta(days=config["widget_browser_session_days"])

    async def create_browser_session(
        self, user: UserResponse
    ) -> BrowserSessionResponse:
        if user.role != UserRole.ANONYMOUS or not user.enterprise_id:
            raise HTTPException(status_code=403, detail="Anonymous user required")
        if not self.browser_session_repository:
            raise HTTPException(status_code=503, detail="Browser history unavailable")

        raw_token, token_hash = self._new_browser_token()
        now = datetime.now(UTC)
        expires_at = self._browser_session_expiry()
        await self.browser_session_repository.create_session(
            {
                "token_hash": token_hash,
                "user_id": user.id,
                "enterprise_id": user.enterprise_id,
                "consent_given_at": now,
                "policy_version": config["privacy_policy_version"],
                "created_at": now,
                "last_used_at": now,
                "expires_at": expires_at,
                "revoked_at": None,
            }
        )
        return BrowserSessionResponse(browser_token=raw_token, expires_at=expires_at)

    async def resume_browser_session(
        self, enterprise_id: str, browser_token: str
    ) -> BrowserSessionResumeResponse:
        if not self.browser_session_repository:
            raise HTTPException(status_code=503, detail="Browser history unavailable")

        replacement_token, replacement_hash = self._new_browser_token()
        expires_at = self._browser_session_expiry()
        session = await self.browser_session_repository.consume_and_rotate(
            token_hash=self._hash_browser_token(browser_token),
            enterprise_id=enterprise_id,
            replacement_hash=replacement_hash,
            expires_at=expires_at,
        )
        if not session:
            raise HTTPException(status_code=401, detail="Invalid browser session")

        user = await self.user_service.get_by_id(session["user_id"])
        if (
            not user
            or user.role != UserRole.ANONYMOUS
            or user.enterprise_id != enterprise_id
        ):
            raise HTTPException(status_code=401, detail="Invalid browser session")

        return BrowserSessionResumeResponse(
            access_token=self.create_access_token(user),
            browser_token=replacement_token,
            expires_at=expires_at,
        )

    async def revoke_browser_session(
        self, user: UserResponse, browser_token: str
    ) -> None:
        if user.role != UserRole.ANONYMOUS or not user.enterprise_id:
            raise HTTPException(status_code=403, detail="Anonymous user required")
        if not self.browser_session_repository:
            raise HTTPException(status_code=503, detail="Browser history unavailable")
        await self.browser_session_repository.revoke(
            token_hash=self._hash_browser_token(browser_token),
            user_id=user.id,
            enterprise_id=user.enterprise_id,
        )

    async def accept_invite(
        self, token: str, password: str, privacy_accepted: bool = False
    ) -> None:
        if not self.email_invite_service:
            raise HTTPException(status_code=500, detail="Email service unavailable")
        if not privacy_accepted:
            raise HTTPException(
                status_code=400, detail="Privacy policy must be accepted"
            )
        await self.email_invite_service.accept_invite(token, password, privacy_accepted)
