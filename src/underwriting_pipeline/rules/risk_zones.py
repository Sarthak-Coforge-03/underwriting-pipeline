"""Places all four risk factors in their lab-rule zones at once, from the computed metrics.

Kept apart from zones.py because models/risk.py imports Zone from there.
"""

from underwriting_pipeline.models.risk import RiskMetrics, RiskZones
from underwriting_pipeline.rules.zones import (
    place_bankruptcy_zone,
    place_credit_score_zone,
    place_dti_zone,
    place_ltv_zone,
)


def place_risk_zones(metrics: RiskMetrics) -> RiskZones:
    """Place the credit score, DTI, LTV and bankruptcy recency each in its zone.

    Args:
        metrics: the four factor values code computed.

    Returns:
        RiskZones, e.g. MI-003 (684, 47.0, 94.0, None): refer, refer, approve, approve.
    """
    return RiskZones(
        credit_score=place_credit_score_zone(metrics.credit_score),
        dti=place_dti_zone(metrics.dti_percent),
        ltv=place_ltv_zone(metrics.ltv_percent),
        bankruptcy=place_bankruptcy_zone(metrics.years_since_bankruptcy),
    )
