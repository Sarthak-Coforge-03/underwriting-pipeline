"""What an LLM call costs, priced by the model or deployment it was made to."""

from pydantic import BaseModel, ConfigDict

TOKENS_PER_MILLION = 1_000_000
# Micro-dollars: precise enough for per-call costs, and keeps float noise out of results.
COST_DECIMAL_PLACES = 6


class ModelPrice(BaseModel):
    """One model's token rates, in US dollars per million tokens.

    Attributes:
        input_usd_per_million_tokens: rate for tokens sent.
        output_usd_per_million_tokens: rate for tokens generated, including reasoning.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    input_usd_per_million_tokens: float
    output_usd_per_million_tokens: float


# Keyed by the name the call is made to, which on Foundry is the deployment,
# because that's what's billed. Fast mode costs twice standard Opus 5.5.
PRICE_BY_MODEL = {
    "claude-opus-5-5-fast": ModelPrice(
        input_usd_per_million_tokens=8, output_usd_per_million_tokens=40
    ),
    "claude-opus-5-5": ModelPrice(
        input_usd_per_million_tokens=4, output_usd_per_million_tokens=20
    ),
}


class UnknownModelPrice(LookupError):
    """The model has no entry in PRICE_BY_MODEL, so its calls can't be priced.

    Attributes:
        model: the model or deployment name, e.g. "gpt-x".
    """

    def __init__(self, model: str) -> None:
        """Build the error and its message.

        Args:
            model: the name that had no price.
        """
        super().__init__(f"no price for model {model!r}; add it to PRICE_BY_MODEL")
        self.model = model


def get_model_price(model: str) -> ModelPrice:
    """Return the token rates for a model or deployment.

    Args:
        model: the name the call is made to, e.g. "claude-opus-5-5-fast".

    Returns:
        Its ModelPrice.

    Raises:
        UnknownModelPrice: if PRICE_BY_MODEL has no entry for it.
    """
    if model not in PRICE_BY_MODEL:
        raise UnknownModelPrice(model)
    return PRICE_BY_MODEL[model]


def calculate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """Price billed token counts at the model's rates.

    Args:
        model: the name the call was made to, e.g. "claude-opus-5-5-fast".
        input_tokens: tokens sent.
        output_tokens: tokens generated, including internal reasoning.

    Returns:
        Cost in US dollars, rounded to COST_DECIMAL_PLACES, e.g. 0.136 for 2,000 / 3,000
        on claude-opus-5-5-fast.

    Raises:
        UnknownModelPrice: if the model has no price.
    """
    price = get_model_price(model)
    input_cost_usd = (
        input_tokens * price.input_usd_per_million_tokens / TOKENS_PER_MILLION
    )
    output_cost_usd = (
        output_tokens * price.output_usd_per_million_tokens / TOKENS_PER_MILLION
    )
    return round(input_cost_usd + output_cost_usd, COST_DECIMAL_PLACES)
