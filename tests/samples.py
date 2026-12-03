"""Hand-built sample data shared across test modules; mirrors data/submissions/MI-003.txt."""

from underwriting_pipeline.models.applicant import ApplicantDetails, IntakeExtraction
from underwriting_pipeline.models.evidence import (
    DownPaymentSourceEvidence,
    DurationEvidence,
    IncomeTypeEvidence,
    NumberEvidence,
    OccupancyEvidence,
    PropertyTypeEvidence,
    TextEvidence,
)

REPORT_TEXT_MI003 = """Hi team,

Sending over a new MI request for Jordan Ellis (borrower ID B-1003). Jordan has been
great to work with, very responsive, and is excited about the house, a single-family
place at 418 Alder Lane in Springfield. It will be Jordan's primary residence. Lovely
street, by the way, right next to the park.

Numbers first: the purchase price is $450,000 and we're asking for a 30-year loan of
$423,000, so 6% down. The proposed housing payment (PITI) comes to $2,800/month.

On the job side, Jordan has worked at Northwind Logistics for 4 years as an operations
analyst and states income of $120,000/year, salaried. One thing I should mention:
Jordan switched jobs in August, and the latest paystub shows the new salary.

Other debts are about $800/month (a student loan and one credit card). Our own credit
pull showed a middle score of 690.

The down payment is coming from savings plus a gift from Jordan's parents (that's the
deposit on 9/30). Gift letter to follow; I've chased it twice already.
"""


def build_mi003_details() -> ApplicantDetails:
    """Every MI-003 field as a correct extraction would return it, each quote verbatim from the report.

    Returns:
        ApplicantDetails with no field missing and every quote in REPORT_TEXT_MI003.
    """
    return ApplicantDetails(
        borrower_name=TextEvidence(value="Jordan Ellis", quote="Jordan Ellis"),
        borrower_id=TextEvidence(value="B-1003", quote="borrower ID B-1003"),
        current_employer=TextEvidence(
            value="Northwind Logistics", quote="worked at Northwind Logistics"
        ),
        time_at_current_employer=DurationEvidence(
            value=4, unit="years", quote="Northwind Logistics for 4 years"
        ),
        stated_annual_income=NumberEvidence(
            value=120000, quote="income of $120,000/year"
        ),
        income_type=IncomeTypeEvidence(value="salary", quote="salaried"),
        stated_monthly_debt_payments=NumberEvidence(
            value=800, quote="Other debts are about $800/month"
        ),
        stated_credit_score=NumberEvidence(value=690, quote="middle score of 690"),
        loan_amount=NumberEvidence(value=423000, quote="loan of $423,000"),
        purchase_price=NumberEvidence(
            value=450000, quote="the purchase price is $450,000"
        ),
        proposed_monthly_housing_payment=NumberEvidence(
            value=2800, quote="(PITI) comes to $2,800/month"
        ),
        loan_term=DurationEvidence(value=30, unit="years", quote="30-year loan"),
        property_address=TextEvidence(
            value="418 Alder Lane", quote="418 Alder Lane in Springfield"
        ),
        property_type=PropertyTypeEvidence(
            value="single_family", quote="a single-family place"
        ),
        occupancy=OccupancyEvidence(
            value="primary_residence", quote="It will be Jordan's primary residence"
        ),
        down_payment_source=DownPaymentSourceEvidence(
            value="savings_and_gift", quote="from savings plus a gift"
        ),
    )


def build_mi003_extraction(details: ApplicantDetails) -> IntakeExtraction:
    """Wrap details in the LLM output shape, with MI-003's conflict and pending gift letter.

    Args:
        details: the extracted fields, e.g. build_mi003_details() or an edited copy.

    Returns:
        An IntakeExtraction with one conflict and one pending document.
    """
    return IntakeExtraction(
        details=details,
        conflicts=[
            "Says 4 years at Northwind Logistics but also that Jordan switched jobs in August."
        ],
        pending_documents=["Gift letter"],
    )
