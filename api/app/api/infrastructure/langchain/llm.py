from langchain_core.language_models.chat_models import BaseChatModel

from app.api.infrastructure.langchain.config import LangChainConfig
from app.api.infrastructure.langchain.providers import resolve_provider


def get_llm(
    streaming: bool = True,
    provider: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
) -> BaseChatModel:
    provider = provider or LangChainConfig.MODEL_PROVIDER
    model = model or LangChainConfig.MODEL_NAME
    if not model:
        raise ValueError("MODEL_NAME is not configured")
    provider_definition, client_factory = resolve_provider(provider)
    configured_api_key = api_key or LangChainConfig.API_KEY
    if not configured_api_key:
        raise ValueError("MODEL_API_KEY is not configured")

    return client_factory.create_chat(
        provider_definition,
        model=model,
        api_key=configured_api_key,
        temperature=LangChainConfig.TEMPERATURE,
        max_tokens=LangChainConfig.MAX_TOKENS,
        streaming=streaming,
    )
