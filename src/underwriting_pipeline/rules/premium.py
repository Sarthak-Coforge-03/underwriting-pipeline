"""Sets an approval's premium tier from the risk tier, in code, so it's reproducible."""

from underwriting_pipeline.models.decision import PremiumTier
from underwriting_pipeline.models.risk import RiskTier

PREMIUM_TIER_BY_RISK_TIER: dict[RiskTier, PremiumTier] = {
    "low": "standard",
    "moderate": "elevated",
    "high": "high",
}


def assign_premium_tier(risk_tier: RiskTier) -> PremiumTier:
    """Pick the premium tier an approval is priced at.

    Args:
        risk_tier: the scorecard's tier, "low", "moderate" or "high".

    Returns:
        "standard", "elevated" or "high", e.g. "elevated" for a moderate risk.
    """
    return PREMIUM_TIER_BY_RISK_TIER[risk_tier]
