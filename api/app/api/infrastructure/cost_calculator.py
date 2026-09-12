from dataclasses import dataclass

from app.config import config

TRIAL_EMBEDDING_LIMIT_USD = 3.0
TRIAL_REPLY_LIMIT_USD = 4.0


@dataclass(frozen=True)
class TokenPricing:
    input_per_1m: float
    output_per_1m: float


# Applied when the configured provider:model pair is not in the table below.
# Configurable because the right guess depends on which model you switched to,
# and pessimistic by default: an unpriced model should overstate its cost and
# trip the spend cap early rather than bill silently until the invoice arrives.
FALLBACK_REPLY_PRICING = TokenPricing(
    input_per_1m=float(config.get("fallback_input_per_1m_usd", 0.22)),
    output_per_1m=float(config.get("fallback_output_per_1m_usd", 1.4)),
)

# Add an entry here whenever MODEL_NAME changes, otherwise usage is charged at
# the fallback rate and the numbers in GET /usage drift from the real bill.
REPLY_PRICING: dict[str, TokenPricing] = {
    "openai:gpt-4o-mini": TokenPricing(input_per_1m=0.15, output_per_1m=0.60),
    # Same model, spelling that has appeared in older configs.
    "openai:gpt4o-mini": TokenPricing(input_per_1m=0.15, output_per_1m=0.60),
    "openai:gpt-5.4-nano-2026-03-17": TokenPricing(
        input_per_1m=0.22, output_per_1m=1.4
    ),
}

FALLBACK_EMBEDDING_PRICE_PER_1M = 0.02

EMBEDDING_PRICING_PER_1M: dict[str, float] = {
    "openai:text-embedding-3-small": 0.02,
}


def calculate_reply_cost(
    input_tokens: int,
    output_tokens: int,
    provider: str,
    model: str,
) -> float:
    pricing = REPLY_PRICING.get(f"{provider}:{model}", FALLBACK_REPLY_PRICING)
    return (input_tokens / 1_000_000) * pricing.input_per_1m + (
        output_tokens / 1_000_000
    ) * pricing.output_per_1m


def calculate_embedding_cost(token_count: int, provider: str, model: str) -> float:
    price = EMBEDDING_PRICING_PER_1M.get(
        f"{provider}:{model}",
        FALLBACK_EMBEDDING_PRICE_PER_1M,
    )
    return (token_count / 1_000_000) * price
