from datetime import datetime
from typing import Annotated

from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.infrastructure.database import get_database

ERASURE_TOKEN_COLLECTION_NAME = "erasure_tokens"


class ErasureTokenRepository:
    """
    Short-lived, single-use confirmations for `DELETE /users/me/data`.

    Only the hash of the token is stored, for the same reason password hashes
    are: whoever can read this collection should not thereby be able to erase
    anybody's data.

    Not a `BaseRepository` subclass -- the only reads it should ever support are
    the consuming ones below, and inheriting `get_by_id`/`update` would offer a
    way to look a token up without spending it.
    """

    def __init__(self, db: Annotated[AsyncIOMotorDatabase, Depends(get_database)]):
        self.collection = db[ERASURE_TOKEN_COLLECTION_NAME]

    async def ensure_indexes(self) -> None:
        await self.collection.create_index("expires_at", expireAfterSeconds=0)
        await self.collection.create_index("token_hash", unique=True)

    async def issue(
        self, *, token_hash: str, user_id: str, expires_at: datetime
    ) -> None:
        await self.ensure_indexes()
        await self.collection.insert_one(
            {
                "token_hash": token_hash,
                "user_id": user_id,
                "expires_at": expires_at,
            }
        )

    async def consume(self, *, token_hash: str, user_id: str, now: datetime) -> bool:
        """
        Spend a token, atomically.

        `find_one_and_delete` is what makes it single-use: two concurrent
        requests carrying the same token cannot both match, so a replayed
        confirmation cannot drive a second erasure. `user_id` is part of the
        filter so a token issued to one caller can never confirm another's
        deletion, and the expiry is checked here as well as by the TTL index --
        Mongo's TTL sweeper runs about once a minute, so it is a cleanup
        mechanism, not an access control.
        """
        await self.ensure_indexes()
        document = await self.collection.find_one_and_delete(
            {
                "token_hash": token_hash,
                "user_id": user_id,
                "expires_at": {"$gt": now},
            }
        )
        return document is not None

    async def delete_by_user(self, user_id: str) -> int:
        result = await self.collection.delete_many({"user_id": user_id})
        return result.deleted_count
