from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.conversation.conversation_models import ConversationStatus
from app.api.infrastructure.database import BaseRepository, get_database


class AnalyticsRepository(BaseRepository):
    def __init__(self, db: Annotated[AsyncIOMotorDatabase, Depends(get_database)]):
        super().__init__(db, "conversations")

    async def get_summary(self, enterprise_id: str, days: int) -> dict:
        start_date = datetime.now(UTC) - timedelta(days=days)
        pipeline = [
            {
                "$match": {
                    "enterprise_id": enterprise_id,
                    "status": ConversationStatus.CLOSED.value,
                    "updated_at": {"$gte": start_date},
                }
            },
            {
                "$facet": {
                    "by_day": [
                        {
                            "$group": {
                                "_id": {
                                    "$dateToString": {
                                        "format": "%Y-%m-%d",
                                        "date": "$updated_at",
                                    }
                                },
                                "count": {"$sum": 1},
                            }
                        },
                        {"$sort": {"_id": 1}},
                    ],
                    "by_employee": [
                        {"$match": {"assigned_employee_id": {"$ne": None}}},
                        {
                            "$group": {
                                "_id": {
                                    "employee_id": "$assigned_employee_id",
                                    "employee_email": "$assigned_employee_email",
                                },
                                "count": {"$sum": 1},
                            }
                        },
                        {"$sort": {"count": -1}},
                    ],
                }
            },
        ]
        results = await self.collection.aggregate(pipeline).to_list(length=1)
        if not results:
            return {"by_day": [], "by_employee": []}
        return results[0]

    async def get_employee_detail(
        self, enterprise_id: str, employee_id: str, days: int
    ) -> list[dict]:
        start_date = datetime.now(UTC) - timedelta(days=days)
        pipeline = [
            {
                "$match": {
                    "enterprise_id": enterprise_id,
                    "assigned_employee_id": employee_id,
                    "status": ConversationStatus.CLOSED.value,
                    "updated_at": {"$gte": start_date},
                }
            },
            {
                "$group": {
                    "_id": {
                        "$dateToString": {
                            "format": "%Y-%m-%d",
                            "date": "$updated_at",
                        }
                    },
                    "count": {"$sum": 1},
                }
            },
            {"$sort": {"_id": 1}},
        ]
        results = await self.collection.aggregate(pipeline).to_list(length=None)
        return [{"date": r["_id"], "count": r["count"]} for r in results]
