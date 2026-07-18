from typing import Annotated

from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.infrastructure.database import BaseRepository, get_database


class DocumentRepository(BaseRepository):
    def __init__(self, db: Annotated[AsyncIOMotorDatabase, Depends(get_database)]):
        super().__init__(db, "documents")

    async def get_by_enterprise(
        self,
        enterprise_id: str,
        skip: int = 0,
        limit: int = 20,
        internal_use_only: bool | None = None,
    ) -> tuple[list[dict], int]:
        query = {"enterprise_id": enterprise_id}
        if internal_use_only is False:
            query["$or"] = [
                {"internal_use_only": False},
                {"internal_use_only": {"$exists": False}},
            ]
        elif internal_use_only is True:
            query["internal_use_only"] = internal_use_only
        cursor = (
            self.collection.find(query).sort("uploaded_at", -1).skip(skip).limit(limit)
        )
        documents = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            documents.append(doc)
        total = await self.collection.count_documents(query)
        return documents, total

    async def get_by_enterprise_and_project(
        self,
        enterprise_id: str,
        project: str,
        skip: int = 0,
        limit: int = 20,
        internal_use_only: bool | None = None,
    ) -> tuple[list[dict], int]:
        query = {"enterprise_id": enterprise_id, "project": project}
        if internal_use_only is False:
            query["$or"] = [
                {"internal_use_only": False},
                {"internal_use_only": {"$exists": False}},
            ]
        elif internal_use_only is True:
            query["internal_use_only"] = internal_use_only
        cursor = (
            self.collection.find(query).sort("uploaded_at", -1).skip(skip).limit(limit)
        )
        documents = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            documents.append(doc)
        total = await self.collection.count_documents(query)
        return documents, total
