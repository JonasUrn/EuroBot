"""In-memory Chroma helpers for vector tenancy tests.

Uses `chromadb.EphemeralClient` so Chroma's real `where` filter semantics are
exercised, paired with a deterministic fake embedding function so no network
call or OpenAI key is needed.
"""

import hashlib

import chromadb
from langchain_chroma import Chroma
from langchain_core.documents import Document as LangChainDocument
from langchain_core.embeddings import Embeddings

from app.api.infrastructure.langchain.vector_store import VectorStoreAdapter

EMBEDDING_DIMENSIONS = 64


class FakeEmbeddings(Embeddings):
    """Deterministic bag-of-words embeddings: similar text -> similar vectors."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * EMBEDDING_DIMENSIONS
        for token in text.lower().split():
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            bucket = digest[0] % EMBEDDING_DIMENSIONS
            vector[bucket] += 1.0
        norm = sum(value * value for value in vector) ** 0.5
        if norm == 0:
            # Chroma rejects zero vectors for cosine space.
            return [1.0] + [0.0] * (EMBEDDING_DIMENSIONS - 1)
        return [value / norm for value in vector]


def make_in_memory_adapter(collection_name: str = "test_chunks") -> VectorStoreAdapter:
    client = chromadb.EphemeralClient()
    store = Chroma(
        client=client,
        collection_name=collection_name,
        embedding_function=FakeEmbeddings(),
    )
    return VectorStoreAdapter(store)


def make_chunk(
    *,
    text: str,
    document_id: str,
    enterprise_id: str,
    chunk_index: int = 0,
    internal_use_only: bool = False,
) -> LangChainDocument:
    """Build a chunk shaped exactly like DocumentService indexes them."""
    return LangChainDocument(
        page_content=text,
        metadata={
            "document_id": document_id,
            "enterprise_id": enterprise_id,
            "org_id": enterprise_id,
            "project": "test project",
            "filename": f"{document_id}.txt",
            "content_type": "text/plain",
            "internal_use_only": internal_use_only,
            "chunk_index": chunk_index,
        },
    )
