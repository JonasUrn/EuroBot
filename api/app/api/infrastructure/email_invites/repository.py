from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.infrastructure.database import BaseRepository, get_database
from app.api.infrastructure.email_invites.models import AuthTokenType


class AuthTokenRepository(BaseRepository):
    def __init__(self, db: Annotated[AsyncIOMotorDatabase, Depends(get_database)]):
        super().__init__(db, "auth_tokens")

    async def create_token(
        self,
        *,
        user_id: str,
        token_hash: str,
        token_type: AuthTokenType,
        expires_at: datetime,
    ) -> dict:
        return await self.create(
            {
                "user_id": user_id,
                "token_hash": token_hash,
                "token_type": token_type.value,
                "expires_at": expires_at,
                "created_at": datetime.now(UTC),
                "used_at": None,
            }
        )

    async def get_valid_token(
        self, *, token_hash: str, token_type: AuthTokenType
    ) -> dict | None:
        doc = await self.collection.find_one(
            {
                "token_hash": token_hash,
                "token_type": token_type.value,
                "used_at": None,
            }
        )
        if doc:
            doc["id"] = str(doc.pop("_id"))
        return doc

    async def invalidate_user_tokens(
        self, *, user_id: str, token_type: AuthTokenType
    ) -> None:
        await self.collection.update_many(
            {
                "user_id": user_id,
                "token_type": token_type.value,
                "used_at": None,
            },
            {"$set": {"used_at": datetime.now(UTC)}},
        )

    async def mark_used(self, token_id: str) -> dict | None:
        return await self.update(token_id, {"used_at": datetime.now(UTC)})
