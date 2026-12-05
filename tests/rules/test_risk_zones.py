from underwriting_pipeline.models.risk import RiskMetrics, RiskZones
from underwriting_pipeline.rules.risk_zones import place_risk_zones


def test_place_risk_zones_mi003_metrics() -> None:
    """MI-003 (credit 684, DTI 47.0, LTV 94.0, no bankruptcy): refer, refer, approve, approve."""
    metrics = RiskMetrics(
        credit_score=684,
        dti_percent=47.0,
        ltv_percent=94.0,
        years_since_bankruptcy=None,
    )

    zones = place_risk_zones(metrics)

    assert zones == RiskZones(
        credit_score="refer", dti="refer", ltv="approve", bankruptcy="approve"
    )
