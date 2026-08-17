import logging
from typing import Annotated

from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import BulkWriteError

from app.api.infrastructure.database import get_database

logger = logging.getLogger(__name__)

PII_TOKEN_MAP_COLLECTION_NAME = "pii_token_map"

_DUPLICATE_KEY = 11000


class PiiVaultRepository:
    """
    The token <-> value vault, scoped by conversation.

    Values are stored encrypted and are never queried by content: lookups go
    through `value_hash`, because Fernet ciphertext is non-deterministic and the
    same email encrypted twice does not compare equal. The collection carries a
    24h TTL index created at startup (see infrastructure/indexes.py), which is
    what bounds the vault -- it is a re-hydration cache, not a second copy of the
    conversation.
    """

    def __init__(self, db: Annotated[AsyncIOMotorDatabase, Depends(get_database)]):
        self.collection = db[PII_TOKEN_MAP_COLLECTION_NAME]

    async def get_by_conversation(self, conversation_id: str) -> list[dict]:
        cursor = self.collection.find(
            {"conversation_id": conversation_id}, projection={"_id": 0}
        )
        return await cursor.to_list(length=None)

    async def delete_by_conversation(self, conversation_id: str) -> int:
        result = await self.collection.delete_many({"conversation_id": conversation_id})
        return result.deleted_count

    async def insert_many(self, entries: list[dict]) -> None:
        if not entries:
            return
        try:
            await self.collection.insert_many(entries, ordered=False)
        except BulkWriteError as error:
            # Two requests on one conversation can mint a token for the same
            # value concurrently. Both rows describe the same mapping, so the
            # loser is dropped rather than retried; anything that is not a
            # duplicate key is a real failure and must surface.
            offending = error.details.get("writeErrors", [])
            if any(entry.get("code") != _DUPLICATE_KEY for entry in offending):
                raise
            logger.info("Discarded %d duplicate PII vault entries", len(offending))
