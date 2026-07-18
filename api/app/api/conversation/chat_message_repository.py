from typing import Annotated

from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.infrastructure.database import BaseRepository, get_database


class ChatMessageRepository(BaseRepository):
    def __init__(self, db: Annotated[AsyncIOMotorDatabase, Depends(get_database)]):
        super().__init__(db, "chat_messages")

    async def get_by_conversation(
        self, conversation_id: str, skip: int = 0, limit: int = 50
    ) -> tuple[list[dict], int]:
        query = {"conversation_id": conversation_id}

        cursor = (
            self.collection.find(query).sort("created_at", 1).skip(skip).limit(limit)
        )
        messages = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            messages.append(doc)

        total = await self.collection.count_documents(query)
        return messages, total

    async def get_recent_for_context(
        self, conversation_id: str, limit: int = 10
    ) -> list[dict]:
        query = {"conversation_id": conversation_id}

        cursor = self.collection.find(query).sort("created_at", -1).limit(limit)
        messages = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            messages.append(doc)

        return list(reversed(messages))

    async def delete_by_conversation(self, conversation_id: str) -> int:
        result = await self.collection.delete_many({"conversation_id": conversation_id})
        return result.deleted_count

    async def count_by_conversation(self, conversation_id: str) -> int:
        return await self.collection.count_documents(
            {"conversation_id": conversation_id}
        )
