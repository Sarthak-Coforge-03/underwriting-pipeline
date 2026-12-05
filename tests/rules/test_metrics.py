import pytest

from tests.samples import build_b1003_records, build_mi003_details
from underwriting_pipeline.checks.verified_figures import collect_verified_figures
from underwriting_pipeline.models.risk import RiskMetrics
from underwriting_pipeline.rules.errors import MissingRiskInput
from underwriting_pipeline.rules.metrics import compute_risk_metrics


def test_compute_risk_metrics_mi003_from_loan_terms_and_verified_figures() -> None:
    """MI-003: (2,800 + 800) ÷ (92,000 ÷ 12) is DTI 47.0; 423,000 ÷ 450,000 is LTV 94.0."""
    verified = collect_verified_figures(build_b1003_records())

    risk_metrics = compute_risk_metrics(build_mi003_details(), verified)

    assert risk_metrics == RiskMetrics(
        credit_score=684,
        dti_percent=47.0,
        ltv_percent=94.0,
        years_since_bankruptcy=None,
    )


@pytest.mark.parametrize(
    "missing_field_name",
    ["loan_amount", "purchase_price", "proposed_monthly_housing_payment"],
)
def test_compute_risk_metrics_missing_loan_term_raises_missing_risk_input(
    missing_field_name: str,
) -> None:
    """Without the loan amount, price or housing payment, DTI or LTV can't be computed."""
    details = build_mi003_details().model_copy(update={missing_field_name: None})
    verified = collect_verified_figures(build_b1003_records())

    with pytest.raises(MissingRiskInput):
        compute_risk_metrics(details, verified)
