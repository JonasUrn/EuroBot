from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ReturnDocument

from app.api.infrastructure.database import BaseRepository, get_database


class BrowserSessionRepository(BaseRepository):
    def __init__(self, db: Annotated[AsyncIOMotorDatabase, Depends(get_database)]):
        super().__init__(db, "anonymous_browser_sessions")

    async def ensure_indexes(self) -> None:
        await self.collection.create_index("expires_at", expireAfterSeconds=0)
        await self.collection.create_index("token_hash", unique=True)

    async def create_session(self, data: dict) -> dict:
        await self.ensure_indexes()
        return await self.create(data)

    async def consume_and_rotate(
        self,
        *,
        token_hash: str,
        enterprise_id: str,
        replacement_hash: str,
        expires_at: datetime,
    ) -> dict | None:
        await self.ensure_indexes()
        now = datetime.now(UTC)
        document = await self.collection.find_one_and_update(
            {
                "token_hash": token_hash,
                "enterprise_id": enterprise_id,
                "expires_at": {"$gt": now},
                "revoked_at": None,
            },
            {
                "$set": {
                    "token_hash": replacement_hash,
                    "expires_at": expires_at,
                    "last_used_at": now,
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        if document:
            document["id"] = str(document.pop("_id"))
        return document

    async def revoke_all_for_user(self, *, user_id: str) -> int:
        """
        Revoke every live resume credential this user holds, without needing the
        token itself.

        Consent withdrawal has to stop the processing server-side. Routing that
        through `revoke` would make it depend on the browser still holding the
        token it wants to disown -- so a user who cleared their storage, or
        withdrew from a second device, would get a success response and a
        credential that still works.
        """
        result = await self.collection.update_many(
            {"user_id": user_id, "revoked_at": None},
            {"$set": {"revoked_at": datetime.now(UTC)}},
        )
        return result.modified_count

    async def revoke(
        self, *, token_hash: str, user_id: str, enterprise_id: str
    ) -> bool:
        result = await self.collection.update_one(
            {
                "token_hash": token_hash,
                "user_id": user_id,
                "enterprise_id": enterprise_id,
                "revoked_at": None,
            },
            {"$set": {"revoked_at": datetime.now(UTC)}},
        )
        return result.modified_count > 0
