from datetime import datetime
from typing import Annotated, Any

from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.audit.models import AuditRecord
from app.api.infrastructure.database import get_audit_database

AUDIT_COLLECTION_NAME = "audit_log"


class AuditRepository:
    """
    Append-only access to the audit log.

    Deliberately NOT a `BaseRepository` subclass: that base exposes `update` and
    `delete`, and inheriting them would put a mutation path on the audit log one
    autocomplete away. This class has insert and read methods only, and there is
    a test asserting no mutating method exists on it.

    In production the DB user behind `get_audit_database` is additionally scoped
    to `insert` + `find`, so even a mutation issued through
    `repository.collection` directly is refused by the server.
    """

    def __init__(
        self, db: Annotated[AsyncIOMotorDatabase, Depends(get_audit_database)]
    ):
        self.collection = db[AUDIT_COLLECTION_NAME]

    async def insert(self, record: AuditRecord) -> None:
        await self.collection.insert_one(record.model_dump(mode="python"))

    async def get_last(self, chain_id: str) -> dict | None:
        return await self.collection.find_one(
            {"chain_id": chain_id}, sort=[("seq", -1)], projection={"_id": 0}
        )

    async def find_page(
        self, query: dict[str, Any], limit: int, before_seq: int | None = None
    ) -> list[dict]:
        if before_seq is not None:
            query = {**query, "seq": {"$lt": before_seq}}
        cursor = (
            self.collection.find(query, projection={"_id": 0})
            .sort("seq", -1)
            .limit(limit)
        )
        return await cursor.to_list(length=limit)

    async def scope_for_actor(
        self, actor_id: str | None, start: datetime, end: datetime
    ) -> dict[str, Any]:
        """
        Art. 33(3)(a) scope query: what did this actor touch in this window?

        Returns counts and cardinalities only -- never the affected ids. Runs as
        one aggregation so the answer is available in seconds during an incident,
        which is the whole point of having it precomputed rather than assembled
        by hand against a 72-hour deadline. Covered by the
        `(actor_id, timestamp)` index.
        """
        pipeline = [
            {
                "$match": {
                    "actor_id": actor_id,
                    "timestamp": {"$gte": start, "$lte": end},
                }
            },
            {
                "$group": {
                    "_id": None,
                    "total_records": {"$sum": 1},
                    "resources": {"$addToSet": "$resource_id"},
                    "enterprises": {"$addToSet": "$enterprise_id"},
                    "resource_types": {"$push": "$resource_type"},
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "total_records": 1,
                    "distinct_resources": {"$size": "$resources"},
                    "distinct_enterprises": {"$size": "$enterprises"},
                    "resource_types": 1,
                }
            },
        ]
        results = await self.collection.aggregate(pipeline).to_list(length=1)
        if not results:
            return {
                "total_records": 0,
                "distinct_resources": 0,
                "distinct_enterprises": 0,
                "records_by_resource_type": {},
            }

        result = results[0]
        by_type: dict[str, int] = {}
        for resource_type in result.pop("resource_types", []):
            by_type[resource_type] = by_type.get(resource_type, 0) + 1
        result["records_by_resource_type"] = by_type
        return result

    async def iter_chain(self, chain_id: str) -> list[dict]:
        cursor = (
            self.collection.find({"chain_id": chain_id}, projection={"_id": 0})
            .sort("seq", 1)
            .batch_size(500)
        )
        return await cursor.to_list(length=None)
