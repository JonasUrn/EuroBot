import logging

from motor.motor_asyncio import AsyncIOMotorCollection, AsyncIOMotorDatabase
from pymongo.errors import OperationFailure

from app.api.audit.repository import AUDIT_COLLECTION_NAME
from app.api.infrastructure.database import AuditDatabase, Database
from app.api.pii.repository import PII_TOKEN_MAP_COLLECTION_NAME
from app.api.security.repository import SECURITY_INCIDENT_COLLECTION_NAME
from app.config import config

logger = logging.getLogger(__name__)

# Mongo raises these when createIndex is called with the same key pattern but
# different options -- which is exactly what happens when a RETENTION_* value
# changes and the app restarts.
_INDEX_OPTIONS_CONFLICT = 85
_INDEX_KEY_SPECS_CONFLICT = 86

# Raised when the connection's user lacks the privilege. Expected in production
# for the audit database, where the scoped user may hold only insert and find.
_UNAUTHORIZED = 13

SECONDS_PER_DAY = 86400
SECONDS_PER_HOUR = 3600


def _retention_seconds() -> dict[str, int]:
    """
    Collection -> TTL in seconds, from config. Nothing here is hardcoded; the
    numbers must be able to track the published privacy policy without a deploy
    of new code.
    """
    return {
        "chat_messages": config["retention_messages_days"] * SECONDS_PER_DAY,
        "conversations": config["retention_conversations_days"] * SECONDS_PER_DAY,
        "notifications": config["retention_notifications_days"] * SECONDS_PER_DAY,
        "auth_tokens": config["retention_auth_tokens_days"] * SECONDS_PER_DAY,
        # Created by Task C1; the TTL is declared here so the vault can never be
        # introduced without an expiry attached to it.
        "pii_token_map": config["retention_pii_token_map_hours"] * SECONDS_PER_HOUR,
        # Deliberately the longest window here: the record has to outlive the
        # data it authorised. The invariant is enforced in config.py, not left
        # to whoever edits the env vars.
        "consent_records": config["retention_consent_records_days"] * SECONDS_PER_DAY,
    }


async def _ensure_ttl_index(
    db: AsyncIOMotorDatabase, collection_name: str, expire_after_seconds: int
) -> None:
    """
    Idempotent TTL index on `created_at`.

    Re-running with an unchanged window is a no-op. Re-running with a changed
    window would otherwise fail with IndexOptionsConflict, so the conflict is
    caught and the existing index is modified in place -- that is what makes
    editing a RETENTION_* env var actually take effect on the next boot.
    """
    index_name = f"{collection_name}_created_at_ttl"
    collection: AsyncIOMotorCollection = db[collection_name]
    try:
        await collection.create_index(
            "created_at",
            name=index_name,
            expireAfterSeconds=expire_after_seconds,
        )
    except OperationFailure as error:
        if error.code not in (_INDEX_OPTIONS_CONFLICT, _INDEX_KEY_SPECS_CONFLICT):
            raise
        await db.command(
            {
                "collMod": collection_name,
                "index": {
                    "name": index_name,
                    "expireAfterSeconds": expire_after_seconds,
                },
            }
        )
        logger.info("Updated TTL on %s to %ss", collection_name, expire_after_seconds)


async def ensure_audit_indexes(db: AsyncIOMotorDatabase) -> None:
    """
    Indexes for the audit log. Deliberately no TTL: the audit log is the record
    that everything else was deleted, so it must outlive what it describes.

    In production the audit connection's user is scoped to insert + find and
    therefore cannot create indexes. That is not an error -- the indexes are
    created once during setup (see docs/ops/audit-log-mongo-roles.md), and this
    call is a no-op there.
    """
    collection = db[AUDIT_COLLECTION_NAME]
    try:
        # Makes concurrent appends to one chain collide instead of forking it.
        await collection.create_index(
            [("chain_id", 1), ("seq", 1)], name="audit_chain_seq_unique", unique=True
        )
        await collection.create_index(
            [("enterprise_id", 1), ("timestamp", -1)], name="audit_enterprise_time"
        )
        await collection.create_index(
            [("actor_id", 1), ("timestamp", -1)], name="audit_actor_time"
        )
    except OperationFailure as error:
        if error.code != _UNAUTHORIZED:
            raise
        logger.info(
            "Audit indexes not created by the application: the audit user is "
            "scoped to insert and find. They must exist from setup."
        )


async def ensure_pii_vault_indexes(db: AsyncIOMotorDatabase) -> None:
    """
    Uniqueness for the PII vault.

    Both indexes are what make a token stable: one value can hold only one token
    within a conversation, and one token can stand for only one value. Two
    concurrent writers therefore collide instead of silently forking the mapping
    and leaving a placeholder that hydrates to the wrong thing.
    """
    collection = db[PII_TOKEN_MAP_COLLECTION_NAME]
    await collection.create_index(
        [("conversation_id", 1), ("token", 1)],
        name="pii_conversation_token_unique",
        unique=True,
    )
    await collection.create_index(
        [("conversation_id", 1), ("value_hash", 1)],
        name="pii_conversation_value_unique",
        unique=True,
    )


async def ensure_security_indexes(db: AsyncIOMotorDatabase) -> None:
    """
    Indexes for Task E1's incident records.

    Like the audit log, deliberately no TTL: an incident record is the evidence
    that Art. 33 was handled, so it has to outlive the data it describes. Note
    the absence of `security_incidents` from `_retention_seconds()` above -- that
    omission is the decision, not an oversight.
    """
    collection = db[SECURITY_INCIDENT_COLLECTION_NAME]
    # Serves the open-incident lookup on every detector trip, which is the only
    # query on the hot path.
    await collection.create_index(
        [("signal", 1), ("actor_id", 1), ("status", 1)], name="security_open_incident"
    )
    await collection.create_index([("detected_at", -1)], name="security_detected_at")
    await collection.create_index(
        [("enterprise_id", 1), ("detected_at", -1)], name="security_enterprise_time"
    )


async def ensure_indexes() -> None:
    """
    Called once at startup. Creates every retention TTL index, the PII vault
    uniqueness indexes, the audit-log indexes and the security-incident indexes.
    Safe to run repeatedly.
    """
    db = Database.get_db()
    for collection_name, expire_after_seconds in _retention_seconds().items():
        await _ensure_ttl_index(db, collection_name, expire_after_seconds)

    await ensure_pii_vault_indexes(db)
    await ensure_security_indexes(db)
    await ensure_audit_indexes(AuditDatabase.get_db())
    logger.info("Retention, PII vault, security incident and audit indexes ensured")
