from typing import Annotated

from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.infrastructure.database import BaseRepository, get_database


class UserRepository(BaseRepository):
    def __init__(self, db: Annotated[AsyncIOMotorDatabase, Depends(get_database)]):
        super().__init__(db, "users")

    async def get_by_email(self, email: str) -> dict | None:
        return await self.get_by_field("email", email)

    async def get_by_enterprise_id(self, enterprise_id: str) -> list[dict]:
        cursor = self.collection.find(
            {"enterprise_id": enterprise_id, "role": {"$ne": "anonymous"}}
        )
        docs = await cursor.to_list(length=None)
        for doc in docs:
            doc["id"] = str(doc.pop("_id"))
        return docs

    async def update_user_credentials(self, user_id: str, **data) -> dict | None:
        return await self.update(user_id, data)
