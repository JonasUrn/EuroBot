from dataclasses import dataclass
from typing import Protocol

from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI, OpenAIEmbeddings


@dataclass(frozen=True)
class ProviderDefinition:
    """Provider metadata consumed by the generic LLM and embedding factories."""

    identifier: str
    base_url: str | None = None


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


class OpenAICompatibleClientFactory:
    """Adapter for providers implementing the OpenAI chat and embeddings APIs."""

    def create_chat(
        self,
        provider: ProviderDefinition,
        *,
        model: str,
        api_key: str,
        temperature: float,
        max_tokens: int,
        streaming: bool,
    ) -> BaseChatModel:
        kwargs = {
            "api_key": api_key,
            "model": model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "streaming": streaming,
        }
        if provider.base_url:
            kwargs["base_url"] = provider.base_url
        return ChatOpenAI(**kwargs)

    def create_embeddings(
        self,
        provider: ProviderDefinition,
        *,
        model: str,
        api_key: str,
    ) -> Embeddings:
        kwargs = {"api_key": api_key, "model": model}
        if provider.base_url:
            kwargs["base_url"] = provider.base_url
        return OpenAIEmbeddings(**kwargs)


OPENAI_COMPATIBLE_FACTORY = OpenAICompatibleClientFactory()
PROVIDER_REGISTRY: dict[str, tuple[ProviderDefinition, ProviderClientFactory]] = {
    "openai": (ProviderDefinition("openai"), OPENAI_COMPATIBLE_FACTORY),
    "openrouter": (
        ProviderDefinition("openrouter", "https://openrouter.ai/api/v1"),
        OPENAI_COMPATIBLE_FACTORY,
    ),
    "mistral": (
        ProviderDefinition("mistral", "https://api.mistral.ai/v1"),
        OPENAI_COMPATIBLE_FACTORY,
    ),
}


def resolve_provider(provider: str) -> tuple[ProviderDefinition, ProviderClientFactory]:
    normalized = provider.strip().lower()
    try:
        return PROVIDER_REGISTRY[normalized]
    except KeyError as error:
        supported = ", ".join(PROVIDER_REGISTRY)
        raise ValueError(
            f"Unsupported provider '{provider}'. Supported providers: {supported}."
        ) from error
