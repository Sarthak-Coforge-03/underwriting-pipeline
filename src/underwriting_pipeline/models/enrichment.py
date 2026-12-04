"""What enrichment produces: figures copied from the records, and what the LLM found in them.

VerifiedFigures is built by code; EnrichmentFindings is what the LLM returns; Enrichment
is the agent's result, which risk scoring, recommendation and decision_check read.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

# How much a finding matters; any "high" one blocks an automatic approve.
Severity = Literal["low", "medium", "high"]
# The decision-rule factor a finding could move; "none" if it moves none of them.
AffectedFactor = Literal["credit_score", "dti", "ltv", "bankruptcy", "none"]
RecordSource = Literal["credit_report", "employment_record", "property_valuation"]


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


class Discrepancy(BaseModel):
    """The report says one thing and a record says another, e.g. income 120,000 vs 92,000.

    Attributes:
        field_name: the ApplicantDetails field it concerns, e.g. "stated_annual_income".
        report_value: what the report states, e.g. "120,000 per year".
        record_value: what the record states, e.g. "92,000 per year".
        severity: how much it matters.
        affects: the decision factor it could move.
        explanation: one sentence on why it matters.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    field_name: str
    report_value: str
    record_value: str
    severity: Severity
    affects: AffectedFactor
    explanation: str


class NewDataItem(BaseModel):
    """Something in the records the report doesn't mention, e.g. two recent hard inquiries.

    Attributes:
        source: the record it was found in.
        description: what it is, in one sentence.
        severity: how much it matters.
        affects: the decision factor it could move.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    source: RecordSource
    description: str
    severity: Severity
    affects: AffectedFactor


class EnrichmentFindings(BaseModel):
    """What the LLM returns: the differences and additions it found, nothing numeric to trust.

    Attributes:
        discrepancies: report vs record differences; empty if none.
        new_data: record facts the report leaves out; empty if none.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    discrepancies: list[Discrepancy]
    new_data: list[NewDataItem]


class Enrichment(BaseModel):
    """enrichment_agent's result: code-copied figures plus the checked LLM findings.

    Attributes:
        verified: the figures risk scoring computes ratios from.
        discrepancies: report vs record differences, each naming a real applicant field.
        new_data: record facts the report leaves out.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    verified: VerifiedFigures
    discrepancies: list[Discrepancy]
    new_data: list[NewDataItem]
