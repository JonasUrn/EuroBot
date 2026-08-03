import logging
from unittest.mock import MagicMock

import pytest
from hamcrest import assert_that, contains_string, empty, equal_to, is_, is_not
from langchain_core.documents import Document as LangChainDocument
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from app.api.infrastructure.langchain.config import LangChainConfig
from app.api.infrastructure.langchain.rag_chain import RAGChain, get_rag_chain
from app.api.infrastructure.language import detect_supported_language

TENANT_A = "enterprise-alpha"
TENANT_B = "enterprise-beta"


def _make_chain(docs: list[LangChainDocument], enterprise_id: str = TENANT_A):
    """A RAGChain wired to a stub vector store, bypassing __init__ side effects."""
    chain = RAGChain.__new__(RAGChain)
    chain._enterprise_id = enterprise_id
    chain.llm = FakeListChatModel(responses=["stub answer"])
    chain.sources = []

    retriever = MagicMock()
    retriever.invoke = MagicMock(return_value=docs)
    vector_store = MagicMock()
    vector_store.as_retriever = MagicMock(return_value=retriever)
    chain._vector_store = vector_store
    return chain, vector_store, retriever


def _doc(text: str, enterprise_id: str, document_id: str, **metadata):
    return LangChainDocument(
        page_content=text,
        metadata={
            "document_id": document_id,
            "enterprise_id": enterprise_id,
            "org_id": enterprise_id,
            "filename": f"{document_id}.txt",
            **metadata,
        },
    )


async def _consume(stream) -> str:
    return "".join([chunk async for chunk in stream])


class TestRAGChain:
    def test_given_system_prompts_then_include_supported_language_rules(self):
        assert_that(LangChainConfig.SYSTEM_PROMPT, contains_string("Lithuanian"))
        assert_that(LangChainConfig.SYSTEM_PROMPT, contains_string("English"))
        assert_that(
            LangChainConfig.INTERNAL_SYSTEM_PROMPT, contains_string("Lithuanian")
        )

    def test_given_lithuanian_text_when_detecting_language_then_returns_lithuanian(
        self,
    ):
        result = detect_supported_language("Sveiki, ar galite padėti?")

        assert_that(result, equal_to("lithuanian"))

    def test_given_lithuanian_no_data_response_when_determining_type_then_not_answered(
        self,
    ):
        chain = RAGChain.__new__(RAGChain)

        result = chain.determine_response_type(
            "Vidinėje dokumentacijoje neturiu informacijos apie tai."
        )

        assert_that(result, equal_to("not_answered"))

    def test_given_lithuanian_no_documents_response_then_uses_customer_service_specialist_role(
        self,
    ):
        result = LangChainConfig.NO_DOCUMENTS_RESPONSE_BY_LANGUAGE["lithuanian"]

        assert_that(result, contains_string("klientų aptarnavimo specialistu"))
        assert_that("pagalbos" in result, is_(False))

    def test_given_no_history_when_formatting_then_uses_empty_history_message(self):
        chain = RAGChain.__new__(RAGChain)

        result = chain._format_chat_history([])

        assert_that(result, equal_to("No previous messages in this conversation."))

    def test_given_history_when_formatting_then_preserves_roles_and_latest_messages(
        self,
    ):
        chain = RAGChain.__new__(RAGChain)

        result = chain._format_chat_history(
            [
                {"role": "user", "content": "My latest issue is a swollen battery."},
                {
                    "role": "assistant",
                    "content": "Stop using the laptop and request a repair.",
                },
                {"role": "user", "content": "As per latest message, what now?"},
            ]
        )

        assert_that(result, contains_string("Customer: My latest issue"))
        assert_that(result, contains_string("Assistant: Stop using the laptop"))
        assert_that(result, contains_string("Customer: As per latest message"))
        assert_that("\n" in result, is_(True))

    def test_given_long_history_when_formatting_then_keeps_recent_conversation_context(
        self,
    ):
        chain = RAGChain.__new__(RAGChain)

        result = chain._format_chat_history(
            [
                {"role": "user", "content": "old message " * 500},
                {"role": "assistant", "content": "previous answer"},
                {"role": "user", "content": "latest message"},
            ]
        )

        assert_that(result, contains_string("Assistant: previous answer"))
        assert_that(result, contains_string("Customer: latest message"))
        assert_that(len(result) <= 3010, is_(True))


class TestRAGChainTenantScoping:
    async def test_given_valid_tenant_when_streaming_then_retriever_is_tenant_scoped(
        self,
    ):
        chain, vector_store, _ = _make_chain([_doc("alpha refunds", TENANT_A, "doc-a")])

        await _consume(chain.astream(query="refunds?", enterprise_id=TENANT_A))

        vector_store.as_retriever.assert_called_once()
        args, kwargs = vector_store.as_retriever.call_args
        assert_that(args[0], equal_to(TENANT_A))
        assert_that(kwargs["include_internal"], is_(False))
        assert_that(kwargs["k"], equal_to(LangChainConfig.RETRIEVER_TOP_K))
        assert_that(chain.sources, is_not(empty()))

    async def test_given_internal_mode_when_streaming_then_internal_docs_allowed(self):
        chain, vector_store, _ = _make_chain([_doc("runbook", TENANT_A, "doc-a")])

        await _consume(
            chain.astream(
                query="runbook?", enterprise_id=TENANT_A, conversation_mode="internal"
            )
        )

        assert_that(
            vector_store.as_retriever.call_args.kwargs["include_internal"], is_(True)
        )

    @pytest.mark.parametrize("enterprise_id", [None, "", "   ", 123, {"a": 1}])
    async def test_given_missing_or_malformed_tenant_then_raises_before_retrieval(
        self, enterprise_id
    ):
        chain, vector_store, _ = _make_chain([_doc("alpha", TENANT_A, "doc-a")])

        with pytest.raises(ValueError):
            await _consume(chain.astream(query="refunds?", enterprise_id=enterprise_id))

        vector_store.as_retriever.assert_not_called()

    async def test_given_tenant_mismatching_the_chain_then_raises_before_retrieval(
        self,
    ):
        chain, vector_store, _ = _make_chain([_doc("alpha", TENANT_A, "doc-a")])

        with pytest.raises(ValueError):
            await _consume(chain.astream(query="refunds?", enterprise_id=TENANT_B))

        vector_store.as_retriever.assert_not_called()

    async def test_given_no_enterprise_id_argument_then_call_is_a_type_error(self):
        chain, _, _ = _make_chain([_doc("alpha", TENANT_A, "doc-a")])

        with pytest.raises(TypeError):
            await _consume(chain.astream(query="refunds?"))

    async def test_given_foreign_chunk_returned_then_whole_result_set_is_dropped(
        self, caplog
    ):
        chain, _, _ = _make_chain(
            [
                _doc("alpha refunds", TENANT_A, "doc-a"),
                _doc("beta refunds", TENANT_B, "doc-b"),
            ]
        )

        with caplog.at_level(logging.ERROR):
            await _consume(chain.astream(query="refunds?", enterprise_id=TENANT_A))

        assert_that(chain.sources, equal_to([]))
        assert_that(chain._format_docs([]), contains_string("No relevant documents"))
        assert_that(caplog.text, contains_string("cross-tenant vector leak"))

    async def test_given_internal_chunk_in_customer_mode_then_it_is_dropped(self):
        chain, _, _ = _make_chain(
            [
                _doc("alpha public", TENANT_A, "doc-a"),
                _doc("alpha secret", TENANT_A, "doc-a-int", internal_use_only=True),
            ]
        )

        await _consume(chain.astream(query="refunds?", enterprise_id=TENANT_A))

        document_ids = {source.document_id for source in chain.sources}
        assert_that("doc-a-int" in document_ids, is_(False))
        assert_that("doc-a" in document_ids, is_(True))

    def test_given_no_enterprise_id_then_get_rag_chain_rejects_the_call(self):
        with pytest.raises(TypeError):
            get_rag_chain()

    @pytest.mark.parametrize("enterprise_id", [None, "", "  ", 123])
    def test_given_malformed_enterprise_id_then_get_rag_chain_raises(
        self, enterprise_id
    ):
        with pytest.raises(ValueError):
            get_rag_chain(enterprise_id)
