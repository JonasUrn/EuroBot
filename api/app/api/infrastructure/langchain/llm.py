from langchain_core.language_models.chat_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langchain_openai import ChatOpenAI

from app.api.infrastructure.langchain.config import LangChainConfig


def get_llm(
    streaming: bool = True,
    provider: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
) -> BaseChatModel:
    provider = provider or LangChainConfig.MODEL_PROVIDER
    model = model or LangChainConfig.MODEL_NAME
    configured_api_key = api_key or LangChainConfig.API_KEY

    if provider == "openai" and model == "gpt4o-mini":
        model = LangChainConfig.MODEL_NAME

    if not model:
        raise ValueError("MODEL_NAME is not configured")

    if provider == "gemini":
        if not configured_api_key:
            raise ValueError("MODEL_API_KEY is not configured for Gemini")
        return ChatGoogleGenerativeAI(
            google_api_key=configured_api_key,
            model=model,
            temperature=LangChainConfig.TEMPERATURE,
            max_output_tokens=LangChainConfig.MAX_TOKENS,
            streaming=streaming,
        )

    if provider == "openai":
        openai_key = (
            api_key or LangChainConfig.API_KEY or LangChainConfig.OPENAI_API_KEY
        )
        if not openai_key:
            raise ValueError("MODEL_API_KEY is not configured for OpenAI")
        return ChatOpenAI(
            api_key=openai_key,
            model=model,
            temperature=LangChainConfig.TEMPERATURE,
            max_tokens=LangChainConfig.MAX_TOKENS,
            streaming=streaming,
        )

    # groq (default)
    if not configured_api_key:
        raise ValueError("MODEL_API_KEY is not configured for Groq")
    return ChatGroq(
        api_key=configured_api_key,
        model=model,
        temperature=LangChainConfig.TEMPERATURE,
        max_tokens=LangChainConfig.MAX_TOKENS,
        streaming=streaming,
    )
