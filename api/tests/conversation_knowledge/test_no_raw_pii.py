from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.api.conversation_knowledge.repository import ConversationKnowledgeRepository
from app.api.conversation_knowledge.service import ConversationKnowledgeService
from app.api.pii.repository import PiiVaultRepository
from app.api.pii.service import PiiService
from tests.pii.steps import VALID_EMAILS, VALID_IBANS, VALID_LT_PERSONAL_CODES

RAW_MESSAGE = (
    f"My email is {VALID_EMAILS[0]}, my IBAN is {VALID_IBANS[0]} "
    f"and my personal code is {VALID_LT_PERSONAL_CODES[0]}."
)


async def _make_service(test_db, captured: dict):
    """
    A real repository and a captured LLM. The summariser is mocked to echo the
    transcript it was handed, which is what these tests actually inspect.
    """
    repository = ConversationKnowledgeRepository(test_db)
    conversation_repo = MagicMock()
    conversation_repo.get_by_id = AsyncMock(
        return_value={
            "id": "conv_1",
            "enterprise_id": "ent_1",
            "status": "closed",
        }
    )
    message_repo = MagicMock()
    vector_store = MagicMock()
    vector_store.aadd_documents = AsyncMock(return_value=None)

    service = ConversationKnowledgeService(
        repository, conversation_repo, message_repo, vector_store
    )
    return service, message_repo, vector_store


class TestKnowledgeSummariesCarryNoRawPii:
    """
    This is the test that justifies a deliberate decision in Task D2: a user
    erasure does NOT purge `conversation_knowledge` entries or their vectors.

    The reasoning is that summaries are generated from the *stored* transcript,
    and Task C1 stores the masked form -- so the summariser, the embeddings
    provider and the resulting knowledge entry only ever see placeholder
    tokens. If this test ever fails, that decision has to be revisited and the
    erasure cascade extended.
    """

    @pytest.mark.asyncio
    async def test_given_masked_transcript_then_summariser_never_sees_raw_pii(
        self, test_db
    ):
        pii = PiiService(PiiVaultRepository(test_db))
        masked, _ = await pii.mask(
            RAW_MESSAGE, conversation_id="conv_1", enterprise_id="ent_1"
        )

        captured: dict = {}
        service, message_repo, _ = await _make_service(test_db, captured)
        message_repo.get_by_conversation = AsyncMock(
            return_value=(
                [
                    {
                        "role": "user",
                        "content": masked,
                        "created_at": datetime.now(UTC),
                    }
                ],
                1,
            )
        )

        async def _ainvoke(messages):
            captured["transcript"] = messages[-1].content
            return MagicMock(content="## Question\nGeneric\n## Answer\nGeneric")

        llm = MagicMock()
        llm.ainvoke = AsyncMock(side_effect=_ainvoke)

        with patch("app.api.conversation_knowledge.service.get_llm", return_value=llm):
            await service.add_to_knowledge_base(
                conversation_id="conv_1",
                enterprise_id="ent_1",
                created_by_id="emp_1",
                created_by_email="employee@example.com",
            )

        transcript = captured["transcript"]
        assert VALID_EMAILS[0] not in transcript
        assert VALID_IBANS[0] not in transcript
        assert VALID_LT_PERSONAL_CODES[0] not in transcript
        # And the placeholders did survive, so the summary is still about
        # something rather than silently emptied.
        assert "{Email_1}" in transcript

    @pytest.mark.asyncio
    async def test_given_masked_transcript_then_stored_entry_holds_no_raw_pii(
        self, test_db
    ):
        pii = PiiService(PiiVaultRepository(test_db))
        masked, _ = await pii.mask(
            RAW_MESSAGE, conversation_id="conv_1", enterprise_id="ent_1"
        )

        captured: dict = {}
        service, message_repo, vector_store = await _make_service(test_db, captured)
        message_repo.get_by_conversation = AsyncMock(
            return_value=(
                [{"role": "user", "content": masked, "created_at": datetime.now(UTC)}],
                1,
            )
        )

        # The summariser echoes its input, the worst realistic case for leakage.
        async def _ainvoke(messages):
            return MagicMock(content=messages[-1].content)

        llm = MagicMock()
        llm.ainvoke = AsyncMock(side_effect=_ainvoke)

        with patch("app.api.conversation_knowledge.service.get_llm", return_value=llm):
            created = await service.add_to_knowledge_base(
                conversation_id="conv_1",
                enterprise_id="ent_1",
                created_by_id="emp_1",
                created_by_email="employee@example.com",
            )

        stored = await test_db["conversation_knowledge"].find_one(
            {"conversation_id": "conv_1"}
        )
        assert VALID_EMAILS[0] not in stored["summary_markdown"]
        assert VALID_IBANS[0] not in stored["summary_markdown"]
        assert VALID_LT_PERSONAL_CODES[0] not in stored["summary_markdown"]

        # Same for what went to the embeddings provider.
        indexed = vector_store.aadd_documents.await_args.args[0][0]
        assert VALID_EMAILS[0] not in indexed.page_content
        assert created.id
