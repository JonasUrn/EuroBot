from unittest.mock import patch

import pytest
from hamcrest import assert_that, equal_to

from app.api.infrastructure.langchain.llm import get_llm
from app.api.infrastructure.langchain.providers import (
    OPENAI_COMPATIBLE_FACTORY,
    resolve_provider,
)


@pytest.mark.parametrize(
    ("provider", "base_url"),
    [
        ("openai", None),
        ("openrouter", "https://openrouter.ai/api/v1"),
        ("mistral", "https://api.mistral.ai/v1"),
    ],
)
def test_given_supported_provider_when_resolving_then_returns_registered_adapter(
    provider, base_url
):
    definition, factory = resolve_provider(provider)

    assert_that(definition.base_url, equal_to(base_url))
    assert_that(factory, equal_to(OPENAI_COMPATIBLE_FACTORY))


def test_given_unknown_provider_when_resolving_then_raises():
    with pytest.raises(ValueError, match="Unsupported provider 'groq'"):
        resolve_provider("groq")


def test_given_unknown_provider_when_getting_llm_then_raises_without_fallback():
    with pytest.raises(ValueError, match="Unsupported provider 'groq'"):
        get_llm(provider="groq", api_key="test-key")


def test_given_openrouter_when_creating_chat_then_uses_registered_endpoint():
    definition, factory = resolve_provider("openrouter")

    with patch(
        "app.api.infrastructure.langchain.providers.ChatOpenAI"
    ) as chat_model:
        factory.create_chat(
            definition,
            model="openai/gpt-4o-mini",
            api_key="test-key",
            temperature=0.1,
            max_tokens=100,
            streaming=True,
        )

    assert_that(
        chat_model.call_args.kwargs["base_url"],
        equal_to("https://openrouter.ai/api/v1"),
    )


def test_given_mistral_when_creating_embeddings_then_uses_registered_endpoint():
    definition, factory = resolve_provider("mistral")

    with patch(
        "app.api.infrastructure.langchain.providers.OpenAIEmbeddings"
    ) as embeddings:
        factory.create_embeddings(
            definition,
            model="mistral-embed",
            api_key="test-key",
        )

    assert_that(
        embeddings.call_args.kwargs["base_url"],
        equal_to("https://api.mistral.ai/v1"),
    )
