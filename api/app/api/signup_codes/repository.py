from datetime import UTC, datetime
from typing import Annotated

from bson import ObjectId
from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.infrastructure.database import BaseRepository, get_database


class SignupCodeRepository(BaseRepository):
    def __init__(self, db: Annotated[AsyncIOMotorDatabase, Depends(get_database)]):
        super().__init__(db, "signup_codes")

    async def get_by_hash(self, code_hash: str) -> dict | None:
        return await self.get_by_field("code_hash", code_hash)

    async def list_all(self, status: str = "all") -> list[dict]:
        now = datetime.now(UTC)
        query: dict = {}
        if status == "active":
            query = {"used_at": None, "expires_at": {"$gt": now}}
        elif status == "used":
            query = {"used_at": {"$ne": None}}
        elif status == "expired":
            query = {"used_at": None, "expires_at": {"$lte": now}}

        cursor = self.collection.find(query).sort("created_at", -1)
        results = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            results.append(doc)
        return results

    async def mark_used_conditional(
        self, *, code_id: str, used_for_email: str
    ) -> dict | None:
        now = datetime.now(UTC)
        result = await self.collection.find_one_and_update(
            {"_id": ObjectId(code_id), "used_at": None},
            {"$set": {"used_at": now, "used_for_email": used_for_email}},
            return_document=True,
        )
        if result:
            result["id"] = str(result.pop("_id"))
        return result

    async def restore(self, code_id: str) -> None:
        await self.collection.update_one(
            {"_id": ObjectId(code_id)},
            {
                "$set": {
                    "used_at": None,
                    "used_for_email": None,
                    "used_for_enterprise_id": None,
                }
            },
        )

    async def finalize(self, code_id: str, enterprise_id: str) -> None:
        await self.collection.update_one(
            {"_id": ObjectId(code_id)},
            {"$set": {"used_for_enterprise_id": enterprise_id}},
        )

    async def revoke(self, code_id: str) -> bool:
        now = datetime.now(UTC)
        result = await self.collection.update_one(
            {"_id": ObjectId(code_id), "used_at": None},
            {"$set": {"used_at": now, "used_for_email": "REVOKED"}},
        )
        return result.modified_count > 0
