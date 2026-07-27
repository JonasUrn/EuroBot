from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.conversation.conversation_models import (
    ConversationScope,
    ConversationStatus,
)
from app.api.infrastructure.database import BaseRepository, get_database


class ConversationRepository(BaseRepository):
    def __init__(self, db: Annotated[AsyncIOMotorDatabase, Depends(get_database)]):
        super().__init__(db, "conversations")

    async def get_by_user(
        self,
        user_id: str,
        status: str | None = None,
        mode: str | None = None,
        skip: int = 0,
        limit: int = 20,
    ) -> tuple[list[dict], int]:
        query: dict = {"user_id": user_id}
        if status:
            query["status"] = status
        if mode == "customer":
            query["$or"] = [{"mode": "customer"}, {"mode": {"$exists": False}}]
        elif mode:
            query["mode"] = mode

        cursor = (
            self.collection.find(query).sort("updated_at", -1).skip(skip).limit(limit)
        )
        conversations = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            conversations.append(doc)

        total = await self.collection.count_documents(query)
        return conversations, total

    async def get_by_enterprise(
        self,
        enterprise_id: str,
        status: str | None = None,
        mode: str | None = None,
        scope: str | None = None,
        employee_id: str | None = None,
        skip: int = 0,
        limit: int = 20,
    ) -> tuple[list[dict], int]:
        query: dict = {"enterprise_id": enterprise_id}
        if status:
            query["status"] = status

        # Mode and scope both need an $or, so they are combined under $and
        # rather than one overwriting the other.
        clauses: list[dict] = []
        if mode == "customer":
            clauses.append(
                {"$or": [{"mode": "customer"}, {"mode": {"$exists": False}}]}
            )
        elif mode:
            query["mode"] = mode

        if scope == ConversationScope.MINE.value:
            clauses.append({"assigned_employee_id": employee_id})
        elif scope == ConversationScope.MINE_OR_UNASSIGNED.value:
            clauses.append(
                {
                    "$or": [
                        {"assigned_employee_id": employee_id},
                        {"assigned_employee_id": None},
                    ]
                }
            )

        if clauses:
            query["$and"] = clauses

        if status == ConversationStatus.OPEN.value:
            sort_field, sort_order = "last_user_message_at", 1
        else:
            sort_field, sort_order = "updated_at", -1

        cursor = (
            self.collection.find(query)
            .sort(sort_field, sort_order)
            .skip(skip)
            .limit(limit)
        )
        conversations = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            conversations.append(doc)

        total = await self.collection.count_documents(query)
        return conversations, total

    async def update_title(self, conversation_id: str, title: str) -> dict | None:
        return await self.update(conversation_id, {"title": title})

    async def update_last_user_message_at(
        self, conversation_id: str, timestamp: datetime
    ) -> None:
        await self.update(conversation_id, {"last_user_message_at": timestamp})

    async def assign(
        self, conversation_id: str, employee_id: str, employee_email: str
    ) -> dict | None:
        return await self.update(
            conversation_id,
            {
                "assigned_employee_id": employee_id,
                "assigned_employee_email": employee_email,
                "status": ConversationStatus.EMPLOYEE.value,
                "updated_at": datetime.now(UTC),
            },
        )

    async def unassign(self, conversation_id: str) -> dict | None:
        return await self.update(
            conversation_id,
            {
                "assigned_employee_id": None,
                "assigned_employee_email": None,
                "status": ConversationStatus.OPEN.value,
                "updated_at": datetime.now(UTC),
            },
        )
