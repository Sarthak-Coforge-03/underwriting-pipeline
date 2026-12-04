"""What enrichment works from and produces: a borrower's records and the figures copied from them."""

from pydantic import BaseModel, ConfigDict

from underwriting_pipeline.records.models import (
    CreditReport,
    EmploymentRecord,
    PropertyValuation,
)


class BorrowerRecords(BaseModel):
    """One borrower's three third-party records, kept together so they travel as one value.

    Attributes:
        credit_report: from the credit bureau.
        employment_record: as confirmed by the employer.
        property_valuation: estimated value of the property being bought.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    credit_report: CreditReport
    employment_record: EmploymentRecord
    property_valuation: PropertyValuation


class VerifiedFigures(BaseModel):
    """Figures copied from the records by code, never by the LLM; risk scoring's ratios use these.

    Attributes:
        credit_score: the bureau's score, 300 to 850.
        monthly_debt_payments: sum of all accounts' monthly payments, in dollars.
        annual_income: current salary confirmed by the employer, in dollars.
        current_employer: the current employer's name.
        months_at_current_employer: whole months from start date to the verification date.
        estimated_property_value: the valuation's estimate, in dollars.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    credit_score: int
    monthly_debt_payments: int
    annual_income: int
    current_employer: str
    months_at_current_employer: int
    estimated_property_value: int
