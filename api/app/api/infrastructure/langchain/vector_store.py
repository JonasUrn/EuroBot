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


class VectorStoreAdapter:
    def __init__(self, store: Chroma):
        self._store = store

    def as_retriever(self) -> BaseRetriever:
        return self._store.as_retriever()

    async def aadd_documents(
        self, documents, ids: list[str] | None = None
    ) -> list[str] | None:
        aadd_method = getattr(self._store, "aadd_documents", None)
        if callable(aadd_method):
            return await aadd_method(documents, ids=ids)
        return await asyncio.to_thread(self._store.add_documents, documents, ids=ids)

    async def delete_document(self, document_id: str) -> None:
        delete_method = self._store.delete
        where_filters = [
            {"document_id": document_id},
            {"metadata.document_id": document_id},
        ]
        for where in where_filters:
            try:
                await asyncio.to_thread(delete_method, where=where)
            except Exception:
                logger.exception("Failed deleting vectors with filter: %s", where)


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


def get_retriever(
    vector_store: Annotated[VectorStoreAdapter, Depends(get_vector_store)],
) -> BaseRetriever | None:
    return vector_store.as_retriever()


async def index_documents(enterprise_id: str, documents: list[str]) -> int:
    raise NotImplementedError("Document indexing not yet implemented")
