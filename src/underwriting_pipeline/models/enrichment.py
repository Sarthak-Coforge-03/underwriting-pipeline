"""What enrichment produces: figures copied from the records, and what the LLM found in them.

VerifiedFigures is built by code; EnrichmentFindings is what the LLM returns, without IDs;
Enrichment is the agent's result, with each finding numbered by code (D1…, N1…), which
risk scoring, recommendation and decision_check read.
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
        years_since_bankruptcy: whole years from the most recent bankruptcy or
            foreclosure to the credit report's date; None if there is none.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    credit_score: int
    monthly_debt_payments: int
    annual_income: int
    current_employer: str
    months_at_current_employer: int
    estimated_property_value: int
    years_since_bankruptcy: int | None


class DiscrepancyFinding(BaseModel):
    """A difference as the LLM reports it: the report says one thing, a record another.

    Has no ID: code numbers it afterwards (see Discrepancy), so IDs are never invented.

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


class Discrepancy(DiscrepancyFinding):
    """A checked difference, numbered by code, e.g. D1: income 120,000 vs 92,000.

    Later steps cite it by item_id, e.g. a risk signal resting on "D1".

    Attributes:
        item_id: "D" plus its position in the reply, from 1, e.g. "D1".
        (plus every DiscrepancyFinding attribute)
    """

    item_id: str


class NewDataFinding(BaseModel):
    """Something in the records the report doesn't mention, as the LLM reports it.

    Has no ID: code numbers it afterwards (see NewDataItem), so IDs are never invented.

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


class NewDataItem(NewDataFinding):
    """A record fact the report leaves out, numbered by code, e.g. N1: two recent inquiries.

    Later steps cite it by item_id, e.g. a risk signal resting on "N1".

    Attributes:
        item_id: "N" plus its position in the reply, from 1, e.g. "N1".
        (plus every NewDataFinding attribute)
    """

    item_id: str


class EnrichmentFindings(BaseModel):
    """What the LLM returns: the differences and additions it found, nothing numeric to trust.

    Attributes:
        discrepancies: report vs record differences, without IDs; empty if none.
        new_data: record facts the report leaves out, without IDs; empty if none.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    discrepancies: list[DiscrepancyFinding]
    new_data: list[NewDataFinding]


class Enrichment(BaseModel):
    """enrichment_agent's result: code-copied figures plus the checked LLM findings.

    Attributes:
        verified: the figures risk scoring computes ratios from.
        discrepancies: report vs record differences, each naming a real applicant field,
            numbered D1, D2… in reply order.
        new_data: record facts the report leaves out, numbered N1, N2… in reply order.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    verified: VerifiedFigures
    discrepancies: list[Discrepancy]
    new_data: list[NewDataItem]
