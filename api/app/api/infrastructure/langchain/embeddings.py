from typing import Annotated

from fastapi import Depends
from langchain_openai import OpenAIEmbeddings

from app.config import config


class EmbeddingsService:
    def __init__(
        self,
        provider: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
    ) -> None:
        provider = provider or config.get("embedding_provider", "openai")
        model = model or config.get("embedding_model", "text-embedding-3-small")

        if provider == "voyage":
            # Keep fallback support during migration and rollback windows.
            from langchain_voyageai import VoyageAIEmbeddings

            self._embeddings = VoyageAIEmbeddings(
                voyage_api_key=api_key or config.get("voyage_api_key", ""),
                model=config.get("voyage_model", "voyage-4"),
            )
            return

        self._embeddings = OpenAIEmbeddings(
            api_key=api_key or config.get("openai_api_key", ""),
            model=model,
        )

    def get_embeddings(self):
        return self._embeddings


def get_embeddings_service(
    service: Annotated["EmbeddingsService", Depends()],
) -> "EmbeddingsService":
    return service
