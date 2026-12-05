"""The risk scorecard: zone points plus signal points, capped, then a tier.

Claude labels, code scores: Claude only picks signal types, and every point here traces
to a zone or a signal. The points are starting values, to be tuned against the 3 cases.
"""

from underwriting_pipeline.models.risk import (
    RiskScorecard,
    RiskSignalType,
    RiskTier,
    RiskZones,
)
from underwriting_pipeline.rules.zones import Zone

ZONE_POINTS: dict[Zone, int] = {"approve": 0, "refer": 20, "decline": 40}
SIGNAL_POINTS: dict[RiskSignalType, int] = {
    "income_overstated": 15,
    "undisclosed_public_record": 15,
    "undisclosed_debt": 10,
    "tenure_misstated": 10,
    "recent_job_change": 10,
    "possible_new_debt": 10,
    "late_payments": 10,
    "credit_score_mismatch": 5,
    "pending_document": 5,
}
MAX_SCORE = 100
MODERATE_TIER_MIN_SCORE = 20
HIGH_TIER_MIN_SCORE = 50


def score_risk(zones: RiskZones, signal_types: list[RiskSignalType]) -> RiskScorecard:
    """Add up zone and signal points, cap the total at MAX_SCORE and set the tier.

    Args:
        zones: the four factors' zones.
        signal_types: the signals Claude picked; a type listed twice counts once.

    Returns:
        RiskScorecard, e.g. MI-003's zones with no signals: 40 + 0 = 40, "moderate".
    """
    zone_points = _add_zone_points(zones)
    signal_points = _add_signal_points(signal_types)
    score = min(zone_points + signal_points, MAX_SCORE)
    return RiskScorecard(
        zone_points=zone_points,
        signal_points=signal_points,
        score=score,
        tier=assign_tier(score),
    )


def assign_tier(score: int) -> RiskTier:
    """Tier a score: low below 20, moderate 20 to 49, high 50 and up.

    Args:
        score: the capped score, 0 to 100.

    Returns:
        "low", "moderate" or "high".
    """
    if score >= HIGH_TIER_MIN_SCORE:
        return "high"
    if score >= MODERATE_TIER_MIN_SCORE:
        return "moderate"
    return "low"


def _add_zone_points(zones: RiskZones) -> int:
    """Sum the points of the four factors' zones.

    Args:
        zones: the four factors' zones.

    Returns:
        0 to 160, e.g. 40 for two refer zones and two approve zones.
    """
    factor_zones = [zones.credit_score, zones.dti, zones.ltv, zones.bankruptcy]
    zone_points = 0
    for factor_zone in factor_zones:
        zone_points += ZONE_POINTS[factor_zone]
    return zone_points


def _add_signal_points(signal_types: list[RiskSignalType]) -> int:
    """Sum each distinct signal type's points once, however many times it's listed.

    Args:
        signal_types: the signals Claude picked.

    Returns:
        The points, e.g. 25 for income_overstated twice and recent_job_change once.
    """
    counted_signal_types = set()
    signal_points = 0
    for signal_type in signal_types:
        if signal_type in counted_signal_types:
            continue
        counted_signal_types.add(signal_type)
        signal_points += SIGNAL_POINTS[signal_type]
    return signal_points
