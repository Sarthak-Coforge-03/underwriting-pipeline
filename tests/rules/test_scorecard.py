from typing import get_args

import pytest

from underwriting_pipeline.models.risk import (
    RiskScorecard,
    RiskSignalType,
    RiskTier,
    RiskZones,
)
from underwriting_pipeline.rules.scorecard import (
    SIGNAL_POINTS,
    assign_tier,
    score_risk,
)

ALL_APPROVE_ZONES = RiskZones(
    credit_score="approve", dti="approve", ltv="approve", bankruptcy="approve"
)


def test_score_risk_adds_zone_points() -> None:
    """MI-003's zones (credit and DTI refer, LTV and bankruptcy approve), no signals: 40, moderate."""
    zones = RiskZones(
        credit_score="refer", dti="refer", ltv="approve", bankruptcy="approve"
    )

    scorecard = score_risk(zones, [])

    assert scorecard == RiskScorecard(
        zone_points=40, signal_points=0, score=40, tier="moderate"
    )


def test_score_risk_counts_a_repeated_signal_once() -> None:
    """income_overstated twice (15 once) plus recent_job_change (10) gives 25 signal points."""
    signal_types: list[RiskSignalType] = [
        "income_overstated",
        "income_overstated",
        "recent_job_change",
    ]

    scorecard = score_risk(ALL_APPROVE_ZONES, signal_types)

    assert scorecard == RiskScorecard(
        zone_points=0, signal_points=25, score=25, tier="moderate"
    )


def test_score_risk_caps_score_at_100() -> None:
    """Every factor in decline (4 × 40 = 160), as for MI-002, scores 100, high."""
    zones = RiskZones(
        credit_score="decline", dti="decline", ltv="decline", bankruptcy="decline"
    )

    scorecard = score_risk(zones, [])

    assert scorecard == RiskScorecard(
        zone_points=160, signal_points=0, score=100, tier="high"
    )


@pytest.mark.parametrize(
    ("score", "expected_tier"),
    [
        pytest.param(19, "low", id="19_highest_low"),
        pytest.param(20, "moderate", id="20_lowest_moderate"),
        pytest.param(49, "moderate", id="49_highest_moderate"),
        pytest.param(50, "high", id="50_lowest_high"),
    ],
)
def test_assign_tier_boundaries(score: int, expected_tier: RiskTier) -> None:
    """Low below 20, moderate 20 to 49, high 50 and up."""
    tier = assign_tier(score)

    assert tier == expected_tier


def test_signal_points_cover_every_signal_type() -> None:
    """Each signal Claude may pick has points, so adding a signal without points fails here."""
    signal_types = set(get_args(RiskSignalType))

    assert set(SIGNAL_POINTS) == signal_types
