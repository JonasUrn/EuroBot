from typing import Annotated

from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.infrastructure.database import BaseRepository, get_database


class OrgSettingsRepository(BaseRepository):
    def __init__(self, db: Annotated[AsyncIOMotorDatabase, Depends(get_database)]):
        super().__init__(db, "enterprise_settings")

    async def get_by_enterprise_id(self, enterprise_id: str) -> dict | None:
        return await self.get_by_field("enterprise_id", enterprise_id)

    async def increment_fields(
        self, enterprise_id: str, increments: dict
    ) -> dict | None:
        await self.collection.update_one(
            {"enterprise_id": enterprise_id},
            {"$inc": increments},
        )
        return await self.get_by_enterprise_id(enterprise_id)

    async def get_all(self) -> list[dict]:
        cursor = self.collection.find({}, {"enterprise_id": 1, "title": 1, "logo": 1})
        results = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            results.append(doc)
        return results
