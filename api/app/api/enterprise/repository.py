from typing import Annotated

from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.infrastructure.database import BaseRepository, get_database


class EnterpriseRepository(BaseRepository):
    def __init__(self, db: Annotated[AsyncIOMotorDatabase, Depends(get_database)]):
        super().__init__(db, "enterprises")

    async def get_by_email(self, email: str) -> dict | None:
        return await self.get_by_field("email", email)

    async def get_by_name(self, name: str) -> dict | None:
        return await self.get_by_field("name", name)

    async def count_active_companies(self) -> int:
        return await self.collection.count_documents(
            {"name": {"$not": {"$regex": "testdemo", "$options": "i"}}}
        )
