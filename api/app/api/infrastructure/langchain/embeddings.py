from typing import Annotated

from fastapi import Depends

from app.api.infrastructure.langchain.providers import resolve_provider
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
        provider_definition, client_factory = resolve_provider(provider)

        configured_api_key = api_key or config.get("embedding_api_key", "")
        if not model:
            raise ValueError("EMBEDDING_MODEL is not configured")
        if not configured_api_key:
            raise ValueError("EMBEDDING_API_KEY is not configured")

        self._embeddings = client_factory.create_embeddings(
            provider_definition,
            model=model,
            api_key=configured_api_key,
        )

    def get_embeddings(self):
        return self._embeddings


def get_embeddings_service(
    service: Annotated["EmbeddingsService", Depends()],
) -> "EmbeddingsService":
    return service
