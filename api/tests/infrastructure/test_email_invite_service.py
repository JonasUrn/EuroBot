import hashlib
import re
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import HTTPException
from hamcrest import assert_that, equal_to, is_not, none

from app.api.infrastructure.email_invites.models import AuthTokenType
from app.api.infrastructure.email_invites.repository import AuthTokenRepository
from app.api.infrastructure.email_invites.sender import OutboxEmailSender
from app.api.infrastructure.email_invites.service import EmailInviteService
from app.api.user.models import UserCreate, UserRole, UserStatus
from app.api.user.repository import UserRepository
from app.api.user.service import UserService
from app.config import config


def _extract_token(message: str) -> str:
    match = re.search(r"token=([A-Za-z0-9\-_]+)", message)
    return match.group(1) if match else ""


@pytest.mark.asyncio
async def test_given_pending_user_when_invite_sent_then_outbox_contains_link_and_token_saved(
    test_db,
):
    user_service = UserService(UserRepository(test_db))
    token_repo = AuthTokenRepository(test_db)
    service = EmailInviteService(token_repo, user_service, OutboxEmailSender(test_db))
    config.values["frontend_base_url"] = "http://localhost:3000"

    suffix = uuid.uuid4().hex[:8]
    user = await user_service.create(
        UserCreate(
            email=f"invite_{suffix}@test.com",
            role=UserRole.EMPLOYEE,
            enterprise_id="ent_1",
            status=UserStatus.PENDING,
            password=None,
        )
    )

    await service.send_invite_email(user.id, user.email)
    outbox = await test_db["email_outbox"].find_one({"to_email": user.email})
    assert_that(outbox, is_not(none()))

    token = _extract_token(outbox["body"])
    assert_that(token == "", equal_to(False))

    saved = await token_repo.get_valid_token(
        token_hash=hashlib.sha256(token.encode()).hexdigest(),
        token_type=AuthTokenType.INVITE,
    )
    assert_that(saved, is_not(none()))


@pytest.mark.asyncio
async def test_given_valid_invite_token_when_accepting_then_user_becomes_active(
    test_db,
):
    user_service = UserService(UserRepository(test_db))
    token_repo = AuthTokenRepository(test_db)
    service = EmailInviteService(token_repo, user_service, OutboxEmailSender(test_db))
    config.values["frontend_base_url"] = "http://localhost:3000"

    suffix = uuid.uuid4().hex[:8]
    user = await user_service.create(
        UserCreate(
            email=f"accept_{suffix}@test.com",
            role=UserRole.EMPLOYEE,
            enterprise_id="ent_1",
            status=UserStatus.PENDING,
            password=None,
        )
    )
    await service.send_invite_email(user.id, user.email)
    outbox = await test_db["email_outbox"].find_one({"to_email": user.email})
    token = _extract_token(outbox["body"])

    await service.accept_invite(token, "SecurePassword123!")

    updated = await user_service.repository.get_by_email(user.email)
    assert_that(updated["status"], equal_to(UserStatus.ACTIVE.value))
    assert_that(updated["password_hash"], is_not(none()))


@pytest.mark.asyncio
async def test_given_expired_reset_token_when_resetting_then_raises_400(test_db):
    user_service = UserService(UserRepository(test_db))
    token_repo = AuthTokenRepository(test_db)
    service = EmailInviteService(token_repo, user_service, OutboxEmailSender(test_db))

    suffix = uuid.uuid4().hex[:8]
    user = await user_service.create(
        UserCreate(
            email=f"reset_{suffix}@test.com",
            role=UserRole.EMPLOYEE,
            enterprise_id="ent_1",
            status=UserStatus.ACTIVE,
            password="OldPassword123!",
        )
    )
    raw_token = "expired-token"
    await token_repo.create_token(
        user_id=user.id,
        token_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
        token_type=AuthTokenType.PASSWORD_RESET,
        expires_at=datetime.now(UTC) - timedelta(minutes=1),
    )

    with pytest.raises(HTTPException) as exc:
        await service.reset_password(raw_token, "NewPassword123!")

    assert_that(exc.value.status_code, equal_to(400))
