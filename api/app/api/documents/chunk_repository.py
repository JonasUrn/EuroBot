from typing import Annotated

from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.infrastructure.database import BaseRepository, get_database


class DocumentChunkRepository(BaseRepository):
    def __init__(self, db: Annotated[AsyncIOMotorDatabase, Depends(get_database)]):
        super().__init__(db, "document_chunks")

    async def create_many(self, chunks: list[dict]) -> int:
        if not chunks:
            return 0
        result = await self.collection.insert_many(chunks)
        return len(result.inserted_ids)

    async def delete_by_document_id(self, document_id: str) -> int:
        result = await self.collection.delete_many({"document_id": document_id})
        return result.deleted_count
