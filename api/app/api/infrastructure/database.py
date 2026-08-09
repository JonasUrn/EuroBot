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


class AuditDatabase:
    """
    Separate connection for the append-only audit log.

    The audit log lives in its own database inside the same cluster so that a
    production Mongo/Atlas deployment can grant this connection's user `insert`
    and `find` on `audit_log` and nothing else, while the main application user
    has no grant on the audit database at all. That is what makes the log
    append-only in a way application code cannot bypass. In dev both URIs point
    at the same auth-less Mongo and the separation is app-layer only.

    See docs/ops/audit-log-mongo-roles.md.
    """

    client: AsyncIOMotorClient = None
    db: AsyncIOMotorDatabase = None

    @classmethod
    def connect(cls):
        cls.client = AsyncIOMotorClient(config["mongodb_audit_uri"])
        cls.db = cls.client[config["audit_database_name"]]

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


def get_audit_database() -> AsyncIOMotorDatabase:
    return AuditDatabase.get_db()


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
