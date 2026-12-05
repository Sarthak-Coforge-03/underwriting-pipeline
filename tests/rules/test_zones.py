import pytest

from underwriting_pipeline.rules.zones import (
    Zone,
    place_bankruptcy_zone,
    place_credit_score_zone,
    place_dti_zone,
    place_ltv_zone,
)


@pytest.mark.parametrize(
    ("credit_score", "expected_zone"),
    [
        pytest.param(700, "approve", id="700_lowest_approve"),
        pytest.param(699, "refer", id="699_highest_refer"),
        pytest.param(620, "refer", id="620_lowest_refer"),
        pytest.param(619, "decline", id="619_highest_decline"),
    ],
)
def test_place_credit_score_zone_boundaries(
    credit_score: int, expected_zone: Zone
) -> None:
    """700 and up approve, 620 to 699 refer, below 620 decline."""
    zone = place_credit_score_zone(credit_score)

    assert zone == expected_zone


@pytest.mark.parametrize(
    ("dti_percent", "expected_zone"),
    [
        pytest.param(43.0, "approve", id="43.0_highest_approve"),
        pytest.param(43.1, "refer", id="43.1_lowest_refer"),
        pytest.param(50.0, "refer", id="50.0_highest_refer"),
        pytest.param(50.1, "decline", id="50.1_lowest_decline"),
    ],
)
def test_place_dti_zone_boundaries(dti_percent: float, expected_zone: Zone) -> None:
    """DTI up to 43% approves, up to 50% refers, above 50% declines."""
    zone = place_dti_zone(dti_percent)

    assert zone == expected_zone


@pytest.mark.parametrize(
    ("ltv_percent", "expected_zone"),
    [
        pytest.param(95.0, "approve", id="95.0_highest_approve"),
        pytest.param(95.1, "refer", id="95.1_lowest_refer"),
        pytest.param(97.0, "refer", id="97.0_highest_refer"),
        pytest.param(97.1, "decline", id="97.1_lowest_decline"),
    ],
)
def test_place_ltv_zone_boundaries(ltv_percent: float, expected_zone: Zone) -> None:
    """LTV up to 95% approves, up to 97% refers, above 97% declines."""
    zone = place_ltv_zone(ltv_percent)

    assert zone == expected_zone


@pytest.mark.parametrize(
    ("years_since_bankruptcy", "expected_zone"),
    [
        pytest.param(None, "approve", id="never_bankrupt"),
        pytest.param(7, "approve", id="7_years_approve"),
        pytest.param(6, "refer", id="6_years_refer"),
        pytest.param(4, "refer", id="4_years_refer"),
        pytest.param(3, "decline", id="3_years_decline"),
    ],
)
def test_place_bankruptcy_zone_boundaries(
    years_since_bankruptcy: int | None, expected_zone: Zone
) -> None:
    """No bankruptcy or 7+ years approve, 4 to 6 years refer, under 4 years decline."""
    zone = place_bankruptcy_zone(years_since_bankruptcy)

    assert zone == expected_zone
