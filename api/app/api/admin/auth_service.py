import json
import logging
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from fastapi import HTTPException

from app.api.admin.models import AdminTokenPayload, AdminTokenResponse
from app.config import config

logger = logging.getLogger(__name__)


def _load_admin_accounts() -> dict[str, str]:
    """Parse ADMIN_ACCOUNTS env JSON into {email_lower: password_hash}."""
    raw = config["admin_accounts_json"]
    try:
        entries = json.loads(raw)
    except json.JSONDecodeError:
        logger.error("ADMIN_ACCOUNTS is not valid JSON; admin login disabled")
        return {}
    if not isinstance(entries, list):
        logger.error("ADMIN_ACCOUNTS must be a JSON array; admin login disabled")
        return {}
    accounts: dict[str, str] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        email = entry.get("email")
        password_hash = entry.get("password_hash")
        if email and password_hash:
            accounts[email.lower().strip()] = password_hash
    return accounts


_ADMIN_ACCOUNTS = _load_admin_accounts()


class AdminAuthService:
    def __init__(self):
        self._secret_key = config["admin_jwt_secret_key"]
        self._algorithm = config["jwt_algorithm"]
        self._expiration_minutes = config["admin_jwt_expiration_minutes"]

    def login(self, email: str, password: str) -> AdminTokenResponse:
        normalized = email.lower().strip()
        password_hash = _ADMIN_ACCOUNTS.get(normalized)
        if not password_hash:
            raise HTTPException(status_code=401, detail="Invalid email or password")
        if not bcrypt.checkpw(password.encode()[:72], password_hash.encode()):
            raise HTTPException(status_code=401, detail="Invalid email or password")

        now = datetime.now(UTC)
        expire = now + timedelta(minutes=self._expiration_minutes)
        payload = {
            "sub": normalized,
            "is_platform_admin": True,
            "exp": int(expire.timestamp()),
            "iat": int(now.timestamp()),
        }
        token = jwt.encode(payload, self._secret_key, algorithm=self._algorithm)
        return AdminTokenResponse(access_token=token)

    def decode_token(self, token: str) -> AdminTokenPayload:
        try:
            payload = jwt.decode(token, self._secret_key, algorithms=[self._algorithm])
        except jwt.ExpiredSignatureError as e:
            raise HTTPException(status_code=401, detail="Token has expired") from e
        except jwt.InvalidTokenError as e:
            raise HTTPException(status_code=401, detail="Invalid token") from e

        if not payload.get("is_platform_admin"):
            raise HTTPException(status_code=401, detail="Invalid token")
        return AdminTokenPayload(
            sub=payload["sub"],
            is_platform_admin=payload["is_platform_admin"],
            exp=payload["exp"],
            iat=payload["iat"],
        )
