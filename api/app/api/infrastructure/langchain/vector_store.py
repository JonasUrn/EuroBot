import asyncio
import logging
from typing import Annotated

import chromadb
from fastapi import Depends
from langchain_chroma import Chroma
from langchain_core.retrievers import BaseRetriever

from app.api.infrastructure.langchain.embeddings import EmbeddingsService
from app.config import config

logger = logging.getLogger(__name__)


def require_enterprise_id(value: object) -> str:
    """Validate a tenant identifier before it reaches vector retrieval.

    Rejects None, empty/whitespace strings and non-string values so that a
    missing or malformed tenant can never fall through to an unscoped search.
    """
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"A non-empty enterprise_id is required for vector retrieval; got {value!r}"
        )
    return value.strip()


def build_tenant_filter(enterprise_id: str, *, include_internal: bool) -> dict:
    """Build the Chroma `where` filter applied before similarity scoring."""
    tenant = {
        "$or": [
            {"enterprise_id": {"$eq": enterprise_id}},
            {"org_id": {"$eq": enterprise_id}},
        ]
    }
    if include_internal:
        return tenant
    return {"$and": [tenant, {"internal_use_only": {"$eq": False}}]}


class VectorStoreAdapter:
    def __init__(self, store: Chroma):
        self._store = store

    def as_retriever(
        self,
        enterprise_id: object,
        *,
        include_internal: bool = False,
        k: int | None = None,
    ) -> BaseRetriever:
        tenant = require_enterprise_id(enterprise_id)
        search_kwargs: dict = {
            "filter": build_tenant_filter(tenant, include_internal=include_internal)
        }
        if k is not None:
            search_kwargs["k"] = k
        return self._store.as_retriever(search_kwargs=search_kwargs)

    async def aadd_documents(
        self, documents, ids: list[str] | None = None
    ) -> list[str] | None:
        aadd_method = getattr(self._store, "aadd_documents", None)
        if callable(aadd_method):
            return await aadd_method(documents, ids=ids)
        return await asyncio.to_thread(self._store.add_documents, documents, ids=ids)

    async def delete_document(self, document_id: str) -> None:
        """Delete every vector for a document. Failures propagate to the caller."""
        await asyncio.to_thread(
            self._store.delete, where={"document_id": {"$eq": document_id}}
        )


def _get_chroma_store(embeddings_service: EmbeddingsService) -> Chroma:
    chroma_host = config.get("chroma_host", "127.0.0.1")
    chroma_port = int(config.get("chroma_port", 8000))
    chroma_ssl = config.get("chroma_ssl", "false").lower() == "true"
    chroma_collection = config.get("chroma_collection_name", "document_chunks")
    chroma_auth_token = config.get("chroma_auth_token", "")
    cloudflare_access_client_id = config.get("cloudflare_access_client_id", "")
    cloudflare_access_client_secret = config.get("cloudflare_access_client_secret", "")

    headers = {}
    if chroma_auth_token:
        headers["Authorization"] = f"Bearer {chroma_auth_token}"

    if cloudflare_access_client_id and cloudflare_access_client_secret:
        headers["CF-Access-Client-Id"] = cloudflare_access_client_id
        headers["CF-Access-Client-Secret"] = cloudflare_access_client_secret

    logger.info(
        "Vector search using Chroma host=%s port=%s ssl=%s collection=%s",
        chroma_host,
        chroma_port,
        chroma_ssl,
        chroma_collection,
    )

    try:
        client = chromadb.HttpClient(
            host=chroma_host,
            port=chroma_port,
            ssl=chroma_ssl,
            headers=headers or None,
        )
    except Exception as exc:
        raise ValueError(
            "Failed to connect to Chroma at "
            f"{chroma_host}:{chroma_port}. Check CHROMA_HOST/CHROMA_PORT."
        ) from exc
    return Chroma(
        client=client,
        collection_name=chroma_collection,
        embedding_function=embeddings_service.get_embeddings(),
    )


def get_vector_store(
    embeddings_service: Annotated[EmbeddingsService, Depends()],
) -> VectorStoreAdapter:
    store = _get_chroma_store(embeddings_service)
    return VectorStoreAdapter(store)


async def index_documents(enterprise_id: str, documents: list[str]) -> int:
    raise NotImplementedError("Document indexing not yet implemented")
