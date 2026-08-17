import logging
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends

from app.api.infrastructure.security import get_encryption_service
from app.api.pii import masker
from app.api.pii.masker import TokenMapping
from app.api.pii.models import PiiEntityType
from app.api.pii.repository import PiiVaultRepository
from app.config import config

logger = logging.getLogger(__name__)


class PiiService:
    """
    The boundary between customer data and third-party AI services.

    Masking exists to keep raw identifiers out of what is sent to the LLM and
    the embeddings provider, and out of what is stored alongside it. It is not
    an access-control mechanism: the enterprise's own support staff are entitled
    to see their customers' data, and the read path re-hydrates for them.
    """

    def __init__(self, repository: Annotated[PiiVaultRepository, Depends()]):
        self.repository = repository

    async def mask(
        self, text: str, *, conversation_id: str, enterprise_id: str
    ) -> tuple[str, TokenMapping]:
        """
        Mask `text` and persist any newly minted tokens.

        Returns the mapping as well as the masked text: the caller streaming a
        reply needs it to hydrate placeholders the model echoes back, including
        ones minted by earlier messages in the same conversation.
        """
        if not config["pii_masking_enabled"] or not text:
            return text, TokenMapping()

        mapping = await self.load_mapping(conversation_id)
        masked = masker.mask(text, mapping)
        if mapping.new_entries:
            await self._persist(mapping, conversation_id, enterprise_id)
        return masked, mapping

    async def unmask(self, text: str, *, conversation_id: str) -> str:
        if not config["pii_masking_enabled"] or not text:
            return text
        mapping = await self.load_mapping(conversation_id)
        return masker.unmask(text, mapping)

    async def unmask_all(self, texts: list[str], *, conversation_id: str) -> list[str]:
        """
        Batch form for rendering a whole page of chat history, so one read of
        the vault covers every message instead of one read per message.
        """
        if not config["pii_masking_enabled"] or not texts:
            return texts
        mapping = await self.load_mapping(conversation_id)
        return [masker.unmask(text, mapping) for text in texts]

    def redact(self, text: str) -> str:
        """
        Irreversible redaction for document ingestion. No vault write, and
        therefore no way back -- deliberately different from the chat path,
        which is what keeps the vault from growing without bound.
        """
        if not config["pii_masking_enabled"]:
            return text
        return masker.redact(text)

    async def load_mapping(self, conversation_id: str) -> TokenMapping:
        rows = await self.repository.get_by_conversation(conversation_id)
        encryption = get_encryption_service()

        entries: list[tuple[str, PiiEntityType, str]] = []
        for row in rows:
            try:
                value = encryption.decrypt_at_rest(row["value_ciphertext"])
            except Exception as error:
                # Type only: the exception from a decrypt failure can echo the
                # ciphertext. An undecryptable row means that placeholder stays
                # visible, which is a degraded read, not a data leak.
                logger.error(
                    "Could not decrypt a PII vault entry: %s", type(error).__name__
                )
                continue
            entries.append((row["token"], PiiEntityType(row["entity_type"]), value))
        return TokenMapping(entries)

    async def _persist(
        self, mapping: TokenMapping, conversation_id: str, enterprise_id: str
    ) -> None:
        encryption = get_encryption_service()
        now = datetime.now(UTC)
        await self.repository.insert_many(
            [
                {
                    "conversation_id": conversation_id,
                    "enterprise_id": enterprise_id,
                    "token": token,
                    "entity_type": str(entity_type),
                    "value_ciphertext": encryption.encrypt_at_rest(value),
                    # Deterministic lookup key. Fernet ciphertext is not
                    # comparable, so this is what makes "same value -> same
                    # token" enforceable with a unique index.
                    "value_hash": encryption.hash_secret(value),
                    "created_at": now,
                }
                for token, entity_type, value in mapping.new_entries
            ]
        )
        mapping.new_entries.clear()
