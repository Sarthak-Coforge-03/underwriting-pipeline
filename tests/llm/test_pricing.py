import pytest

from underwriting_pipeline.llm.pricing import UnknownModelPrice, calculate_cost_usd


def test_calculate_cost_usd_fast_deployment_uses_fast_rates() -> None:
    """2,000 / 3,000 tokens on claude-opus-5-5-fast ($8 / $40 per 1M) cost $0.136."""
    cost_usd = calculate_cost_usd(
        model="claude-opus-5-5-fast", input_tokens=2000, output_tokens=3000
    )

    assert cost_usd == 0.136


def test_calculate_cost_usd_standard_model_uses_standard_rates() -> None:
    """The same tokens on claude-opus-5-5 ($4 / $20 per 1M) cost half: $0.068."""
    cost_usd = calculate_cost_usd(
        model="claude-opus-5-5", input_tokens=2000, output_tokens=3000
    )

    assert cost_usd == 0.068


def test_calculate_cost_usd_unknown_model_raises_unknown_model_price() -> None:
    """A model with no entry in PRICE_BY_MODEL ("gpt-x") is refused, never priced at a guess."""
    with pytest.raises(UnknownModelPrice):
        calculate_cost_usd(model="gpt-x", input_tokens=2000, output_tokens=3000)
