import pytest
from hamcrest import assert_that, empty, equal_to, is_, is_not

from app.api.infrastructure.langchain.vector_store import (
    VectorStoreAdapter,
    build_tenant_filter,
    require_enterprise_id,
)
from tests.infrastructure.chroma_fixtures import make_chunk, make_in_memory_adapter

TENANT_A = "enterprise-alpha"
TENANT_B = "enterprise-beta"

# Deliberately near-identical wording across tenants: only the tenant-specific
# fact differs, so similarity alone cannot separate them.
SHARED_QUESTION = "what is the refund policy for returns"
A_TEXT = "refund policy: refunds are processed within 14 days by Alpha support"
B_TEXT = "refund policy: refunds are processed within 14 days by Beta support"

TOP_K = 4


@pytest.fixture
def seeded_adapter() -> VectorStoreAdapter:
    """Tenant B outnumbers tenant A, so an unfiltered top-k returns B only."""
    adapter = make_in_memory_adapter()
    chunks = [
        make_chunk(
            text=f"{B_TEXT} (section {index})",
            document_id=f"doc-b-{index}",
            enterprise_id=TENANT_B,
        )
        for index in range(12)
    ]
    chunks += [
        make_chunk(text=A_TEXT, document_id="doc-a-1", enterprise_id=TENANT_A),
        make_chunk(
            text="alpha internal escalation runbook for refunds",
            document_id="doc-a-internal",
            enterprise_id=TENANT_A,
            internal_use_only=True,
        ),
    ]
    adapter._store.add_documents(
        chunks, ids=[chunk.metadata["document_id"] for chunk in chunks]
    )
    return adapter


class TestTenantFilter:
    def test_given_customer_mode_then_filter_covers_tenant_and_internal_flag(self):
        result = build_tenant_filter(TENANT_A, include_internal=False)

        assert_that(
            result,
            equal_to(
                {
                    "$and": [
                        {
                            "$or": [
                                {"enterprise_id": {"$eq": TENANT_A}},
                                {"org_id": {"$eq": TENANT_A}},
                            ]
                        },
                        {"internal_use_only": {"$eq": False}},
                    ]
                }
            ),
        )

    def test_given_internal_mode_then_filter_covers_tenant_only(self):
        result = build_tenant_filter(TENANT_A, include_internal=True)

        assert_that(
            result,
            equal_to(
                {
                    "$or": [
                        {"enterprise_id": {"$eq": TENANT_A}},
                        {"org_id": {"$eq": TENANT_A}},
                    ]
                }
            ),
        )


class TestRequireEnterpriseId:
    @pytest.mark.parametrize(
        "value", [None, "", "   ", "\n\t", 123, 0, {"enterprise_id": "a"}, ["a"], True]
    )
    def test_given_missing_or_malformed_value_then_raises(self, value):
        with pytest.raises(ValueError):
            require_enterprise_id(value)

    def test_given_padded_value_then_returns_trimmed(self):
        assert_that(require_enterprise_id("  enterprise-alpha "), equal_to(TENANT_A))


class TestCrossTenantRetrieval:
    def test_given_similar_tenant_content_when_retrieving_then_only_own_chunks(
        self, seeded_adapter
    ):
        retriever = seeded_adapter.as_retriever(TENANT_A, k=TOP_K)

        docs = retriever.invoke(SHARED_QUESTION)

        assert_that(docs, is_not(empty()))
        for doc in docs:
            assert_that(doc.metadata["enterprise_id"], equal_to(TENANT_A))

    def test_given_dominant_other_tenant_when_retrieving_then_own_chunk_still_returned(
        self, seeded_adapter
    ):
        """Regression test for top-k applied before the tenant filter.

        Tenant B has 12 near-identical chunks; a global top-4 would be all B and
        tenant A would end up with nothing.
        """
        retriever = seeded_adapter.as_retriever(TENANT_A, k=TOP_K)

        docs = retriever.invoke(SHARED_QUESTION)
        document_ids = {doc.metadata["document_id"] for doc in docs}

        assert_that("doc-a-1" in document_ids, is_(True))

    def test_given_tenant_b_when_retrieving_then_never_sees_tenant_a(
        self, seeded_adapter
    ):
        retriever = seeded_adapter.as_retriever(TENANT_B, k=TOP_K)

        docs = retriever.invoke(SHARED_QUESTION)

        assert_that(docs, is_not(empty()))
        for doc in docs:
            assert_that(doc.metadata["enterprise_id"], equal_to(TENANT_B))

    def test_given_customer_mode_when_retrieving_then_internal_chunks_excluded(
        self, seeded_adapter
    ):
        retriever = seeded_adapter.as_retriever(
            TENANT_A, include_internal=False, k=TOP_K
        )

        docs = retriever.invoke("internal escalation runbook")
        document_ids = {doc.metadata["document_id"] for doc in docs}

        assert_that("doc-a-internal" in document_ids, is_(False))

    def test_given_internal_mode_when_retrieving_then_internal_chunks_included(
        self, seeded_adapter
    ):
        retriever = seeded_adapter.as_retriever(
            TENANT_A, include_internal=True, k=TOP_K
        )

        docs = retriever.invoke("internal escalation runbook")
        document_ids = {doc.metadata["document_id"] for doc in docs}

        assert_that("doc-a-internal" in document_ids, is_(True))

    @pytest.mark.parametrize("enterprise_id", [None, "", "   ", 123, {"a": 1}])
    def test_given_missing_or_malformed_enterprise_id_then_no_retriever_is_built(
        self, seeded_adapter, enterprise_id
    ):
        with pytest.raises(ValueError):
            seeded_adapter.as_retriever(enterprise_id, k=TOP_K)


class TestDeleteDocument:
    async def test_given_document_when_deleting_then_only_its_vectors_are_removed(
        self, seeded_adapter
    ):
        await seeded_adapter.delete_document("doc-a-1")

        docs = seeded_adapter.as_retriever(TENANT_A, k=TOP_K).invoke(SHARED_QUESTION)
        document_ids = {doc.metadata["document_id"] for doc in docs}
        remaining_b = seeded_adapter.as_retriever(TENANT_B, k=TOP_K).invoke(
            SHARED_QUESTION
        )

        assert_that("doc-a-1" in document_ids, is_(False))
        assert_that(remaining_b, is_not(empty()))

    async def test_given_failing_store_when_deleting_then_error_propagates(self):
        class ExplodingStore:
            def delete(self, **kwargs):
                raise RuntimeError("chroma unavailable")

        adapter = VectorStoreAdapter(ExplodingStore())

        with pytest.raises(RuntimeError):
            await adapter.delete_document("doc-a-1")
