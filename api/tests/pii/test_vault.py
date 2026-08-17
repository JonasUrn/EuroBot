import pytest
from hamcrest import assert_that, contains_string, equal_to, has_length, is_, is_not

from app.api.infrastructure.indexes import ensure_pii_vault_indexes
from app.api.infrastructure.security import get_encryption_service
from app.api.pii.repository import PII_TOKEN_MAP_COLLECTION_NAME, PiiVaultRepository
from app.api.pii.service import PiiService
from tests.pii.steps import VALID_EMAILS, VALID_IBANS


def _service(test_db) -> PiiService:
    return PiiService(PiiVaultRepository(test_db))


class TestVaultPersistence:
    @pytest.mark.asyncio
    async def test_given_masked_message_when_stored_then_value_is_encrypted(
        self, test_db
    ):
        await _service(test_db).mask(
            f"reach me at {VALID_EMAILS[0]}",
            conversation_id="conv_1",
            enterprise_id="ent_1",
        )

        rows = await test_db[PII_TOKEN_MAP_COLLECTION_NAME].find({}).to_list(None)

        assert_that(rows, has_length(1))
        assert_that(rows[0]["value_ciphertext"], is_not(contains_string("jonas")))
        assert_that(
            get_encryption_service().decrypt_at_rest(rows[0]["value_ciphertext"]),
            equal_to(VALID_EMAILS[0]),
        )

    @pytest.mark.asyncio
    async def test_given_vault_entry_then_carries_created_at_for_the_ttl(self, test_db):
        # The 24h TTL index is keyed on created_at, so an entry without it would
        # never expire and the vault would grow without bound.
        await _service(test_db).mask(
            VALID_EMAILS[0], conversation_id="conv_1", enterprise_id="ent_1"
        )

        row = await test_db[PII_TOKEN_MAP_COLLECTION_NAME].find_one({})

        assert_that(row["created_at"], is_not(None))

    @pytest.mark.asyncio
    async def test_given_second_message_when_masked_then_reuses_stored_token(
        self, test_db
    ):
        service = _service(test_db)
        first, _ = await service.mask(
            f"I am {VALID_EMAILS[0]}", conversation_id="conv_1", enterprise_id="ent_1"
        )

        second, _ = await service.mask(
            f"again, {VALID_EMAILS[0]}",
            conversation_id="conv_1",
            enterprise_id="ent_1",
        )

        assert_that(first, equal_to("I am {Email_1}"))
        assert_that(second, equal_to("again, {Email_1}"))
        rows = await test_db[PII_TOKEN_MAP_COLLECTION_NAME].find({}).to_list(None)
        assert_that(rows, has_length(1))

    @pytest.mark.asyncio
    async def test_given_two_conversations_then_tokens_are_independent(self, test_db):
        service = _service(test_db)

        await service.mask(
            f"a {VALID_IBANS[0]} b {VALID_EMAILS[0]}",
            conversation_id="conv_1",
            enterprise_id="ent_1",
        )
        other, _ = await service.mask(
            VALID_EMAILS[0], conversation_id="conv_2", enterprise_id="ent_1"
        )

        # Same value, different conversation: the token restarts at 1 and the
        # other conversation's vault is never read.
        assert_that(other, equal_to("{Email_1}"))
        leaked = await service.unmask("{IBAN_1}", conversation_id="conv_2")
        assert_that(leaked, equal_to("{IBAN_1}"))

    @pytest.mark.asyncio
    async def test_given_conversation_when_unmasking_then_values_come_back(
        self, test_db
    ):
        service = _service(test_db)
        original = f"pay {VALID_IBANS[0]} from {VALID_EMAILS[0]}"
        masked, _ = await service.mask(
            original, conversation_id="conv_1", enterprise_id="ent_1"
        )

        restored = await service.unmask(masked, conversation_id="conv_1")

        assert_that(restored, equal_to(original))

    @pytest.mark.asyncio
    async def test_given_conversation_deleted_when_purging_then_vault_emptied(
        self, test_db
    ):
        repository = PiiVaultRepository(test_db)
        await PiiService(repository).mask(
            VALID_EMAILS[0], conversation_id="conv_1", enterprise_id="ent_1"
        )

        purged = await repository.delete_by_conversation("conv_1")

        assert_that(purged, equal_to(1))
        assert_that(await repository.get_by_conversation("conv_1"), equal_to([]))


class TestVaultIndexes:
    @pytest.mark.asyncio
    async def test_given_indexes_when_inserting_a_duplicate_token_then_rejected(
        self, test_db
    ):
        await ensure_pii_vault_indexes(test_db)
        service = _service(test_db)
        await service.mask(
            VALID_EMAILS[0], conversation_id="conv_1", enterprise_id="ent_1"
        )

        # A concurrent writer minting the same mapping collides rather than
        # forking it; the duplicate is dropped and the request still succeeds.
        await service.mask(
            VALID_EMAILS[0], conversation_id="conv_1", enterprise_id="ent_1"
        )

        rows = await test_db[PII_TOKEN_MAP_COLLECTION_NAME].find({}).to_list(None)
        assert_that(rows, has_length(1))

    @pytest.mark.asyncio
    async def test_given_ensure_indexes_then_uniqueness_is_declared(self, test_db):
        await ensure_pii_vault_indexes(test_db)

        indexes = await test_db[PII_TOKEN_MAP_COLLECTION_NAME].index_information()

        assert_that(indexes["pii_conversation_token_unique"]["unique"], is_(True))
        assert_that(indexes["pii_conversation_value_unique"]["unique"], is_(True))
