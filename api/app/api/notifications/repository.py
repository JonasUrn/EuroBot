from typing import Annotated

from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.infrastructure.database import BaseRepository, get_database


class NotificationRepository(BaseRepository):
    def __init__(self, db: Annotated[AsyncIOMotorDatabase, Depends(get_database)]):
        super().__init__(db, "notifications")

    async def get_for_user(
        self, user_id: str, skip: int = 0, limit: int = 50
    ) -> tuple[list[dict], int]:
        cursor = (
            self.collection.find({"user_id": user_id})
            .sort("created_at", -1)
            .skip(skip)
            .limit(limit)
        )
        docs = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            docs.append(doc)
        total = await self.collection.count_documents({"user_id": user_id})
        return docs, total

    async def count_unread(self, user_id: str) -> int:
        return await self.collection.count_documents(
            {"user_id": user_id, "is_read": False}
        )

    async def mark_all_read(self, user_id: str) -> None:
        await self.collection.update_many(
            {"user_id": user_id, "is_read": False},
            {"$set": {"is_read": True}},
        )

    async def delete_all_for_user(self, user_id: str) -> int:
        result = await self.collection.delete_many({"user_id": user_id})
        return result.deleted_count

    async def create_many(self, docs: list[dict]) -> list[dict]:
        if not docs:
            return []
        result = await self.collection.insert_many(docs)
        for doc, inserted_id in zip(docs, result.inserted_ids, strict=True):
            doc["id"] = str(inserted_id)
        return docs
