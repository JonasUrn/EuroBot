from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.consent.models import ConsentRecord
from app.api.infrastructure.database import BaseRepository, get_database

CONSENT_COLLECTION_NAME = "consent_records"


class ConsentRepository(BaseRepository):
    def __init__(self, db: Annotated[AsyncIOMotorDatabase, Depends(get_database)]):
        super().__init__(db, CONSENT_COLLECTION_NAME)

    async def insert(self, record: ConsentRecord) -> dict:
        return await self.create(record.model_dump(mode="python"))

    async def get_active(self, *, user_id: str, consent_type: str) -> dict | None:
        doc = await self.collection.find_one(
            {
                "user_id": user_id,
                "consent_type": consent_type,
                "withdrawn_at": None,
            },
            sort=[("consent_given_at", -1)],
        )
        if doc:
            doc["id"] = str(doc.pop("_id"))
        return doc

    async def list_for_user(self, user_id: str) -> list[dict]:
        cursor = self.collection.find({"user_id": user_id}).sort("consent_given_at", -1)
        documents = await cursor.to_list(length=None)
        for document in documents:
            document["id"] = str(document.pop("_id"))
        return documents

    async def withdraw(self, *, user_id: str, consent_type: str) -> int:
        """
        Stamp every live consent of this type as withdrawn.

        Withdrawing them all rather than only the newest matters: a client that
        posted consent twice would otherwise leave an older record still
        reading as active, and that record is what an auditor would find.
        """
        result = await self.collection.update_many(
            {
                "user_id": user_id,
                "consent_type": consent_type,
                "withdrawn_at": None,
            },
            {"$set": {"withdrawn_at": datetime.now(UTC)}},
        )
        return result.modified_count

    async def delete_by_user(self, user_id: str) -> int:
        result = await self.collection.delete_many({"user_id": user_id})
        return result.deleted_count
