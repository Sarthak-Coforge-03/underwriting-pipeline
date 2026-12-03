"""Which required report fields are missing, computed by code instead of trusted from the LLM."""

from underwriting_pipeline.models.applicant import ApplicantDetails

# Fields underwriting can't decide without. A missing one blocks an automatic approve;
# a missing borrower_id escalates, since no records can be looked up.
REQUIRED_APPLICANT_FIELDS = [
    "borrower_name",
    "borrower_id",
    "current_employer",
    "time_at_current_employer",
    "stated_annual_income",
    "stated_monthly_debt_payments",
    "loan_amount",
    "purchase_price",
    "proposed_monthly_housing_payment",
    "property_address",
    "property_type",
    "occupancy",
]


def find_missing_required_fields(details: ApplicantDetails) -> list[str]:
    """List the required fields the extraction left null.

    Args:
        details: the extracted fields.

    Returns:
        Names of null required fields, in REQUIRED_APPLICANT_FIELDS order; empty if none.
    """
    missing_fields = []
    for field_name in REQUIRED_APPLICANT_FIELDS:
        if getattr(details, field_name) is None:
            missing_fields.append(field_name)
    return missing_fields
