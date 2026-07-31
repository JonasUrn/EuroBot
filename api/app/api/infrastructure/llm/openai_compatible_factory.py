from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from app.api.infrastructure.llm.models import ProviderDefinition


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
