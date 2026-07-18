from typing import Annotated

from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.infrastructure.database import BaseRepository, get_database


class ConversationKnowledgeRepository(BaseRepository):
    def __init__(self, db: Annotated[AsyncIOMotorDatabase, Depends(get_database)]):
        super().__init__(db, "conversation_knowledge")

    async def get_by_enterprise(
        self, enterprise_id: str, skip: int = 0, limit: int = 20
    ) -> tuple[list[dict], int]:
        query = {"enterprise_id": enterprise_id}
        cursor = (
            self.collection.find(query).sort("created_at", -1).skip(skip).limit(limit)
        )
        items = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            items.append(doc)
        total = await self.collection.count_documents(query)
        return items, total

    async def get_by_conversation_id(
        self, conversation_id: str, enterprise_id: str
    ) -> dict | None:
        doc = await self.collection.find_one(
            {"conversation_id": conversation_id, "enterprise_id": enterprise_id}
        )
        if doc:
            doc["id"] = str(doc.pop("_id"))
        return doc

    async def delete_by_enterprise(self, enterprise_id: str) -> int:
        result = await self.collection.delete_many({"enterprise_id": enterprise_id})
        return result.deleted_count
