from typing import get_args

import pytest

from underwriting_pipeline.models.decision import PremiumTier
from underwriting_pipeline.models.risk import RiskTier
from underwriting_pipeline.rules.premium import (
    PREMIUM_TIER_BY_RISK_TIER,
    assign_premium_tier,
)


@pytest.mark.parametrize(
    ("risk_tier", "expected_premium_tier"),
    [
        pytest.param("low", "standard", id="low_is_standard"),
        pytest.param("moderate", "elevated", id="moderate_is_elevated"),
        pytest.param("high", "high", id="high_is_high"),
    ],
)
def test_assign_premium_tier(
    risk_tier: RiskTier, expected_premium_tier: PremiumTier
) -> None:
    """An approval's premium follows the risk tier: low standard, moderate elevated, high high."""
    premium_tier = assign_premium_tier(risk_tier)

    assert premium_tier == expected_premium_tier


def test_premium_tier_covers_every_risk_tier() -> None:
    """Each risk tier has a premium tier, so adding a risk tier without one fails here."""
    risk_tiers = set(get_args(RiskTier))

    assert set(PREMIUM_TIER_BY_RISK_TIER) == risk_tiers
