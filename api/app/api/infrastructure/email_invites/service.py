import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, HTTPException

from app.api.infrastructure.email_invites.models import AuthTokenType
from app.api.infrastructure.email_invites.repository import AuthTokenRepository
from app.api.infrastructure.email_invites.sender import EmailSender, get_email_sender
from app.api.user.models import UserStatus
from app.api.user.service import UserService
from app.config import config


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class EmailInviteService:
    def __init__(
        self,
        token_repository: Annotated[AuthTokenRepository, Depends()],
        user_service: Annotated[UserService, Depends()],
        email_sender: Annotated[EmailSender, Depends(get_email_sender)],
    ):
        self.token_repository = token_repository
        self.user_service = user_service
        self.email_sender = email_sender
        self.frontend_base_url = config["frontend_base_url"].rstrip("/")

    async def send_invite_email(self, user_id: str, user_email: str | None) -> None:
        token = await self._create_token(
            user_id=user_id, token_type=AuthTokenType.INVITE
        )
        link = f"{self.frontend_base_url}/invite/accept?token={token}"
        await self.email_sender.send(
            to_email=user_email,
            subject="You were invited to CS Support Bot",
            body=f"Open this link to create your account password: {link}",
        )

    async def accept_invite(
        self, token: str, password: str, privacy_accepted: bool = False
    ) -> None:
        user = await self._consume_token(token=token, token_type=AuthTokenType.INVITE)
        if user.status != UserStatus.PENDING:
            raise HTTPException(status_code=400, detail="Invite has already been used")
        await self.user_service.set_password_and_activate(
            user.id, password, privacy_accepted
        )

    async def send_password_reset_email(self, email: str) -> None:
        user = await self.user_service.get_by_email(email)
        if not user or user.status != UserStatus.ACTIVE:
            return
        token = await self._create_token(
            user_id=user.id, token_type=AuthTokenType.PASSWORD_RESET
        )
        link = f"{self.frontend_base_url}/reset-password?token={token}"
        await self.email_sender.send(
            to_email=user.email,
            subject="Reset your password",
            body=f"Open this link to reset your password: {link}",
        )

    async def reset_password(self, token: str, password: str) -> None:
        user = await self._consume_token(
            token=token, token_type=AuthTokenType.PASSWORD_RESET
        )
        await self.user_service.update_password(user.id, password)

    async def _create_token(self, *, user_id: str, token_type: AuthTokenType) -> str:
        if token_type == AuthTokenType.PASSWORD_RESET:
            await self.token_repository.invalidate_user_tokens(
                user_id=user_id, token_type=token_type
            )
        raw_token = secrets.token_urlsafe(48)
        expires_at = datetime.now(UTC) + self._get_token_ttl(token_type)
        await self.token_repository.create_token(
            user_id=user_id,
            token_hash=_hash_token(raw_token),
            token_type=token_type,
            expires_at=expires_at,
        )
        return raw_token

    async def _consume_token(self, *, token: str, token_type: AuthTokenType):
        record = await self.token_repository.get_valid_token(
            token_hash=_hash_token(token), token_type=token_type
        )
        if not record:
            raise HTTPException(status_code=400, detail="Invalid or expired token")

        expires_at = record["expires_at"]
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)

        if expires_at < datetime.now(UTC):
            raise HTTPException(status_code=400, detail="Invalid or expired token")
        user = await self.user_service.get_by_id(record["user_id"])
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        await self.token_repository.mark_used(record["id"])
        return user

    @staticmethod
    def _get_token_ttl(token_type: AuthTokenType) -> timedelta:
        if token_type == AuthTokenType.INVITE:
            return timedelta(days=7)
        return timedelta(hours=2)
