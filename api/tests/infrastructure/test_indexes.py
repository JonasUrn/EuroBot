import pytest
from hamcrest import assert_that, empty, equal_to, has_key, is_

from app.api.audit.repository import AUDIT_COLLECTION_NAME
from app.api.infrastructure.database import Database
from app.api.infrastructure.indexes import (
    SECONDS_PER_DAY,
    ensure_indexes,
)
from app.config import config

TTL_COLLECTIONS = (
    "chat_messages",
    "conversations",
    "notifications",
    "auth_tokens",
    "pii_token_map",
)


async def _ttl_indexes(db, collection_name: str) -> dict:
    indexes = await db[collection_name].index_information()
    return {
        name: spec for name, spec in indexes.items() if "expireAfterSeconds" in spec
    }


@pytest.fixture
def _wired_database(test_db):
    Database.db = test_db
    yield test_db


class TestRetentionIndexes:
    @pytest.mark.asyncio
    async def test_given_fresh_database_when_ensuring_then_every_collection_has_a_ttl(
        self, _wired_database, audit_db
    ):
        await ensure_indexes()

        for collection_name in TTL_COLLECTIONS:
            ttl = await _ttl_indexes(_wired_database, collection_name)
            assert_that(
                ttl,
                has_key(f"{collection_name}_created_at_ttl"),
            )

    @pytest.mark.asyncio
    async def test_given_configured_window_when_ensuring_then_ttl_matches_config(
        self, _wired_database, audit_db
    ):
        await ensure_indexes()

        ttl = await _ttl_indexes(_wired_database, "chat_messages")

        assert_that(
            ttl["chat_messages_created_at_ttl"]["expireAfterSeconds"],
            equal_to(config["retention_messages_days"] * SECONDS_PER_DAY),
        )

    @pytest.mark.asyncio
    async def test_given_existing_indexes_when_ensuring_again_then_idempotent(
        self, _wired_database, audit_db
    ):
        await ensure_indexes()
        await ensure_indexes()

        ttl = await _ttl_indexes(_wired_database, "conversations")

        assert_that(len(ttl), equal_to(1))

    @pytest.mark.asyncio
    async def test_given_changed_window_when_ensuring_then_updates_in_place(
        self, _wired_database, audit_db, monkeypatch
    ):
        # Without the collMod fallback this raises IndexOptionsConflict, and
        # editing a RETENTION_* env var would crash the app instead of taking
        # effect.
        await ensure_indexes()
        monkeypatch.setitem(config.values, "retention_messages_days", 1)

        await ensure_indexes()

        ttl = await _ttl_indexes(_wired_database, "chat_messages")
        assert_that(
            ttl["chat_messages_created_at_ttl"]["expireAfterSeconds"],
            equal_to(SECONDS_PER_DAY),
        )

    @pytest.mark.asyncio
    async def test_given_conversations_and_messages_when_ensuring_then_conversations_live_longer(
        self, _wired_database, audit_db
    ):
        # Otherwise a conversation expires before its messages and leaves them
        # orphaned, which is worse than no TTL at all.
        await ensure_indexes()

        messages = await _ttl_indexes(_wired_database, "chat_messages")
        conversations = await _ttl_indexes(_wired_database, "conversations")

        assert_that(
            conversations["conversations_created_at_ttl"]["expireAfterSeconds"]
            > messages["chat_messages_created_at_ttl"]["expireAfterSeconds"],
            is_(True),
        )


class TestAuditLogHasNoTtl:
    @pytest.mark.asyncio
    async def test_given_ensure_indexes_when_run_then_audit_log_has_no_ttl(
        self, _wired_database, audit_db
    ):
        # The audit log is the record that other data was deleted, so it must
        # outlive what it describes.
        await ensure_indexes()

        ttl = await _ttl_indexes(audit_db, AUDIT_COLLECTION_NAME)

        assert_that(ttl, is_(empty()))

    @pytest.mark.asyncio
    async def test_given_ensure_indexes_when_run_then_audit_chain_index_is_unique(
        self, _wired_database, audit_db
    ):
        await ensure_indexes()

        indexes = await audit_db[AUDIT_COLLECTION_NAME].index_information()

        assert_that(indexes, has_key("audit_chain_seq_unique"))
        assert_that(indexes["audit_chain_seq_unique"].get("unique"), is_(True))
