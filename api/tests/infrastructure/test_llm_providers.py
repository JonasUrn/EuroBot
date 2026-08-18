from unittest.mock import patch

import pytest
from hamcrest import assert_that, equal_to

from app.api.infrastructure.langchain.llm import get_llm
from app.api.infrastructure.llm import OPENAI_COMPATIBLE_FACTORY, resolve_provider
from app.config import config, validate_eu_providers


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
        "app.api.infrastructure.llm.openai_compatible_factory.ChatOpenAI"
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


class TestProductionProviderGuard:
    """
    Task F1. EU sovereignty is unconditional in production rather than a mode to
    switch on. `openrouter` stays in the registry because it is genuinely useful
    for testing against cheap models locally, and it is the one remaining way to
    route a real customer conversation to a US broker.
    """

    def _validate(self, environment: str, **overrides):
        originals = {
            key: config.values[key]
            for key in ("environment", "model_provider", "embedding_provider")
        }
        config.values["environment"] = environment
        config.values.update(overrides)
        try:
            # The provider guard alone, not the whole startup validator: the
            # latter also demands production JWT and Fernet secrets, which the
            # test environment deliberately does not have.
            validate_eu_providers()
        finally:
            config.values.update(originals)

    def test_given_openrouter_in_production_when_validating_then_refuses_to_boot(self):
        with pytest.raises(ValueError, match="development-only"):
            self._validate("production", model_provider="openrouter")

    def test_given_openrouter_embeddings_in_production_then_refuses_to_boot(self):
        with pytest.raises(ValueError, match="development-only"):
            self._validate("production", embedding_provider="openrouter")

    def test_given_openrouter_in_development_when_validating_then_allowed(self):
        # The whole point of keeping it: cheap models during local development.
        self._validate("development", model_provider="openrouter")

    def test_given_openai_in_production_when_validating_then_allowed(self):
        self._validate(
            "production", model_provider="openai", embedding_provider="openai"
        )

    def test_given_mistral_in_production_when_validating_then_allowed(self):
        self._validate("production", model_provider="mistral")


def test_given_mistral_when_creating_embeddings_then_uses_registered_endpoint():
    definition, factory = resolve_provider("mistral")

    with patch(
        "app.api.infrastructure.llm.openai_compatible_factory.OpenAIEmbeddings"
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
