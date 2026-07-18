from dataclasses import dataclass

from app.config import config

TRIAL_EMBEDDING_LIMIT_USD = 3.0
TRIAL_REPLY_LIMIT_USD = 4.0
BYOK_STORAGE_LIMIT_BYTES = 40 * 1024 * 1024


@dataclass(frozen=True)
class TokenPricing:
    input_per_1m: float
    output_per_1m: float


REPLY_PRICING: dict[str, TokenPricing] = {
    "openai:gpt-5.4-nano-2026-03-17": TokenPricing(
        input_per_1m=float(config.get("gpt_5_4_nano_input_per_1m_usd", 0.15)),
        output_per_1m=float(config.get("gpt_5_4_nano_output_per_1m_usd", 0.60)),
    ),
    "openai:gpt4o-mini": TokenPricing(input_per_1m=0.15, output_per_1m=0.60),
    "openai:gpt-4o-mini": TokenPricing(input_per_1m=0.15, output_per_1m=0.60),
    "groq:llama-3.1-70b-versatile": TokenPricing(input_per_1m=0.59, output_per_1m=0.79),
    "gemini:gemini-2.0-flash": TokenPricing(input_per_1m=0.10, output_per_1m=0.40),
}

EMBEDDING_PRICING_PER_1M: dict[str, float] = {
    "openai:text-embedding-3-small": 0.02,
    "voyage:voyage-4": 0.12,
}


def calculate_reply_cost(
    input_tokens: int,
    output_tokens: int,
    provider: str,
    model: str,
) -> float:
    pricing = REPLY_PRICING.get(
        f"{provider}:{model}",
        REPLY_PRICING["openai:gpt-5.4-nano-2026-03-17"],
    )
    return (input_tokens / 1_000_000) * pricing.input_per_1m + (
        output_tokens / 1_000_000
    ) * pricing.output_per_1m


def calculate_embedding_cost(token_count: int, provider: str, model: str) -> float:
    price = EMBEDDING_PRICING_PER_1M.get(
        f"{provider}:{model}",
        EMBEDDING_PRICING_PER_1M["openai:text-embedding-3-small"],
    )
    return (token_count / 1_000_000) * price
