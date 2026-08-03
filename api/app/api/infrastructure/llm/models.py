from dataclasses import dataclass


@dataclass(frozen=True)
class ProviderDefinition:
    """Provider metadata consumed by the generic LLM and embedding factories."""

    identifier: str
    base_url: str | None = None
