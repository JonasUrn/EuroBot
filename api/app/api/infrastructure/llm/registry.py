from app.api.infrastructure.llm.models import ProviderDefinition
from app.api.infrastructure.llm.openai_compatible_factory import (
    OPENAI_COMPATIBLE_FACTORY,
)
from app.api.infrastructure.llm.protocols import ProviderClientFactory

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
