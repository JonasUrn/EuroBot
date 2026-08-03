from typing import Protocol

from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel

from app.api.infrastructure.llm.models import ProviderDefinition


class ProviderClientFactory(Protocol):
    def create_chat(
        self,
        provider: ProviderDefinition,
        *,
        model: str,
        api_key: str,
        temperature: float,
        max_tokens: int,
        streaming: bool,
    ) -> BaseChatModel: ...

    def create_embeddings(
        self,
        provider: ProviderDefinition,
        *,
        model: str,
        api_key: str,
    ) -> Embeddings: ...
