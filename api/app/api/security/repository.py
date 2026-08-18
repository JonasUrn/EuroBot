from typing import Annotated

from bson import ObjectId
from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.infrastructure.database import BaseRepository, get_database
from app.api.security.models import IncidentStatus, SecurityIncident, SecuritySignal

SECURITY_INCIDENT_COLLECTION_NAME = "security_incidents"


class SecurityIncidentRepository(BaseRepository):
    """
    Incident storage.

    Lives in the *main* database, not the audit one. In production the audit
    connection's user is scoped to insert + find on `audit_log` alone, so it
    could neither create this collection nor update an open incident. See
    `AuditDatabase` in infrastructure/database.py.
    """

    def __init__(self, db: Annotated[AsyncIOMotorDatabase, Depends(get_database)]):
        super().__init__(db, SECURITY_INCIDENT_COLLECTION_NAME)

    async def insert(self, incident: SecurityIncident) -> dict:
        return await self.create(incident.model_dump(mode="python"))

    async def find_open(
        self, signal: SecuritySignal, actor_id: str | None
    ) -> dict | None:
        """
        The currently-open incident for this signal and actor, if any.

        Sustained activity extends one incident rather than opening a new one on
        every trip, which is what keeps `detected_at` -- and therefore the 72h
        clock -- anchored to the moment of first awareness.
        """
        doc = await self.collection.find_one(
            {
                "signal": str(signal),
                "actor_id": actor_id,
                "status": str(IncidentStatus.OPEN),
            },
            sort=[("detected_at", -1)],
        )
        if doc:
            doc["id"] = str(doc.pop("_id"))
        return doc

    async def extend(
        self, incident_id: str, *, event_window_end, observed_count: int
    ) -> None:
        await self.collection.update_one(
            {"_id": ObjectId(incident_id)},
            {
                "$set": {
                    "event_window_end": event_window_end,
                    "observed_count": observed_count,
                }
            },
        )

    async def find_page(
        self,
        *,
        enterprise_id: str | None,
        limit: int,
        before_id: str | None = None,
    ) -> list[dict]:
        query: dict = {}
        if enterprise_id is not None:
            query["enterprise_id"] = enterprise_id
        if before_id is not None:
            query["_id"] = {"$lt": ObjectId(before_id)}
        cursor = self.collection.find(query).sort("_id", -1).limit(limit)
        docs = await cursor.to_list(length=limit)
        for doc in docs:
            doc["id"] = str(doc.pop("_id"))
        return docs
