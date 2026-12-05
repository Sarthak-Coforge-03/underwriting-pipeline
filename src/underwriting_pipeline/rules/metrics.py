"""Computes the risk factor values (DTI, LTV, score, bankruptcy recency) in code.

Income, debts and property value come from the verified figures, never from the
report; only the loan terms (amount, price, housing payment) come from the report.
"""

from underwriting_pipeline.checks.verified_figures import MONTHS_PER_YEAR
from underwriting_pipeline.models.applicant import ApplicantDetails
from underwriting_pipeline.models.enrichment import VerifiedFigures
from underwriting_pipeline.models.risk import RiskMetrics
from underwriting_pipeline.rules.errors import MissingRiskInput

PERCENT = 100
# The same rounding the zones compare against, so 43.04 is stored and zoned as 43.0.
RATIO_DECIMAL_PLACES = 1


def compute_risk_metrics(
    details: ApplicantDetails, verified: VerifiedFigures
) -> RiskMetrics:
    """Work out the four values the lab-rule zones are placed from.

    Args:
        details: the applicant; gives the loan amount, purchase price and housing payment.
        verified: figures copied from the records; give score, debts, income, value
            and bankruptcy recency.

    Returns:
        RiskMetrics, e.g. MI-003: credit 684, DTI 47.0, LTV 94.0, no bankruptcy.

    Raises:
        MissingRiskInput: if the loan amount, purchase price or housing payment is null.
    """
    return RiskMetrics(
        credit_score=verified.credit_score,
        dti_percent=_compute_dti_percent(details, verified),
        ltv_percent=_compute_ltv_percent(details, verified),
        years_since_bankruptcy=verified.years_since_bankruptcy,
    )


def _compute_dti_percent(details: ApplicantDetails, verified: VerifiedFigures) -> float:
    """(Housing payment + verified monthly debts) ÷ verified monthly income, as a percent.

    Args:
        details: the applicant; gives the proposed monthly housing payment.
        verified: gives the monthly debts and the annual income.

    Returns:
        The percent, rounded to RATIO_DECIMAL_PLACES, e.g. 47.0.

    Raises:
        MissingRiskInput: if the housing payment is null.
    """
    housing_payment = _require_number(details, "proposed_monthly_housing_payment")
    monthly_payments = housing_payment + verified.monthly_debt_payments
    monthly_income = verified.annual_income / MONTHS_PER_YEAR
    return round(monthly_payments / monthly_income * PERCENT, RATIO_DECIMAL_PLACES)


def _compute_ltv_percent(details: ApplicantDetails, verified: VerifiedFigures) -> float:
    """Loan ÷ the lower of purchase price and estimated value, as a percent.

    The lower of the two is used so an over-priced purchase can't hide a thin cushion.

    Args:
        details: the applicant; gives the loan amount and purchase price.
        verified: gives the estimated property value.

    Returns:
        The percent, rounded to RATIO_DECIMAL_PLACES, e.g. 94.0.

    Raises:
        MissingRiskInput: if the loan amount or purchase price is null.
    """
    loan_amount = _require_number(details, "loan_amount")
    purchase_price = _require_number(details, "purchase_price")
    property_value = min(purchase_price, verified.estimated_property_value)
    return round(loan_amount / property_value * PERCENT, RATIO_DECIMAL_PLACES)


def _require_number(details: ApplicantDetails, field_name: str) -> float:
    """Read a number field's value from the applicant, or fail if the report lacks it.

    Args:
        details: the applicant.
        field_name: a NumberEvidence field, e.g. "loan_amount".

    Returns:
        The field's value, e.g. 423000.0.

    Raises:
        MissingRiskInput: if the field is null.
    """
    evidence = getattr(details, field_name)
    if evidence is None:
        raise MissingRiskInput(field_name)
    return evidence.value
