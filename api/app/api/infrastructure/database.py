from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.config import config


class Database:
    client: AsyncIOMotorClient = None
    db: AsyncIOMotorDatabase = None

    @classmethod
    def connect(cls):
        cls.client = AsyncIOMotorClient(config["mongodb_uri"])
        cls.db = cls.client[config["database_name"]]

    @classmethod
    def disconnect(cls):
        if cls.client:
            cls.client.close()

    @classmethod
    def get_db(cls) -> AsyncIOMotorDatabase:
        if cls.db is None:
            cls.connect()
        return cls.db


def get_database() -> AsyncIOMotorDatabase:
    return Database.get_db()


class BaseRepository:
    def __init__(self, db: AsyncIOMotorDatabase, collection_name: str):
        self.collection = db[collection_name]

    async def create(self, data: dict) -> dict:
        result = await self.collection.insert_one(data)
        data["id"] = str(result.inserted_id)
        return data

    async def get_by_id(self, id: str) -> dict | None:
        try:
            oid = ObjectId(id)
        except InvalidId:
            return None
        doc = await self.collection.find_one({"_id": oid})
        if doc:
            doc["id"] = str(doc.pop("_id"))
        return doc

    async def get_by_field(self, field: str, value: Any) -> dict | None:
        doc = await self.collection.find_one({field: value})
        if doc:
            doc["id"] = str(doc.pop("_id"))
        return doc

    async def update(self, id: str, data: dict) -> dict | None:
        await self.collection.update_one({"_id": ObjectId(id)}, {"$set": data})
        return await self.get_by_id(id)

    async def delete(self, id: str) -> bool:
        result = await self.collection.delete_one({"_id": ObjectId(id)})
        return result.deleted_count > 0
