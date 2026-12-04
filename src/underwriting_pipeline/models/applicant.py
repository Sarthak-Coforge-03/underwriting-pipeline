"""The applicant record intake produces: report fields with evidence, plus flags.

IntakeExtraction is what the LLM is asked to return; Applicant is what intake_agent
returns after code has checked it and added the missing-field list.
"""

from pydantic import BaseModel, ConfigDict

from underwriting_pipeline.models.evidence import (
    DownPaymentSourceEvidence,
    DurationEvidence,
    IncomeTypeEvidence,
    NumberEvidence,
    OccupancyEvidence,
    PropertyTypeEvidence,
    TextEvidence,
)


class ApplicantDetails(BaseModel):
    """Every field intake looks for, each with its quote; None when the report doesn't say.

    No field has a default, so each is required-but-nullable: the LLM must answer every
    field, and "absent" is an explicit null rather than a forgotten key.

    Attributes:
        borrower_name: the borrower's name.
        borrower_id: the lookup key for every record, e.g. "B-1003".
        current_employer: the current employer's name.
        time_at_current_employer: how long at that employer, as stated.
        stated_annual_income: yearly income the report states, in dollars.
        income_type: how the borrower is paid (optional).
        stated_monthly_debt_payments: monthly debts excluding the new mortgage, in dollars.
        stated_credit_score: the lender's own credit score (optional).
        loan_amount: in dollars.
        purchase_price: in dollars.
        proposed_monthly_housing_payment: PITI per month, in dollars.
        loan_term: as stated (optional; 360 months if absent).
        property_address: street address of the property.
        property_type: kind of property.
        occupancy: how the borrower will use it.
        down_payment_source: where the down payment comes from (optional).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    borrower_name: TextEvidence | None
    borrower_id: TextEvidence | None
    current_employer: TextEvidence | None
    time_at_current_employer: DurationEvidence | None
    stated_annual_income: NumberEvidence | None
    income_type: IncomeTypeEvidence | None
    stated_monthly_debt_payments: NumberEvidence | None
    stated_credit_score: NumberEvidence | None
    loan_amount: NumberEvidence | None
    purchase_price: NumberEvidence | None
    proposed_monthly_housing_payment: NumberEvidence | None
    loan_term: DurationEvidence | None
    property_address: TextEvidence | None
    property_type: PropertyTypeEvidence | None
    occupancy: OccupancyEvidence | None
    down_payment_source: DownPaymentSourceEvidence | None


class IntakeExtraction(BaseModel):
    """What the LLM returns for one report: the fields, plus what it noticed in the text.

    Attributes:
        details: every field with its evidence.
        conflicts: places where the report contradicts itself, in plain words.
        pending_documents: documents the report says are still to come, e.g. "Gift letter".
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    details: ApplicantDetails
    conflicts: list[str]
    pending_documents: list[str]


class IntakeFlag(BaseModel):
    """One open item from intake, numbered by code so later steps can cite it, e.g. F2.

    Attributes:
        item_id: "F" plus its position across all flags, from 1, e.g. "F2".
        description: the missing field's name (e.g. "property_type"), or the LLM's
            wording of the conflict or pending document.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    item_id: str
    description: str


class IntakeFlags(BaseModel):
    """Reasons a case may not be approved automatically; the decision step reads these.

    Numbered in one sequence, in this order: missing fields, conflicts, pending documents.

    Attributes:
        missing_required_fields: required fields the report lacks, computed by code.
        conflicts: contradictions within the report, from the LLM.
        pending_documents: documents still to come, from the LLM.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    missing_required_fields: list[IntakeFlag]
    conflicts: list[IntakeFlag]
    pending_documents: list[IntakeFlag]


class Applicant(BaseModel):
    """intake_agent's result: checked fields plus flags, for the later pipeline steps.

    Attributes:
        details: every field with evidence that passed the evidence check.
        flags: missing fields, conflicts and pending documents.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    details: ApplicantDetails
    flags: IntakeFlags
