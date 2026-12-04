"""Record models, matching the JSON files field for field."""

from datetime import date

from pydantic import BaseModel, ConfigDict

from underwriting_pipeline.data_access.models import RecordModel


class CreditAccount(RecordModel):
    """One open account on a credit report.

    Attributes:
        creditor: lender name.
        account_type: e.g. "auto_loan", "credit_card", "student_loan".
        balance: amount owed, in dollars.
        monthly_payment: required monthly payment, in dollars.
        status: e.g. "current", "30_days_late".
    """

    creditor: str
    account_type: str
    balance: int
    monthly_payment: int
    status: str


class HardInquiry(RecordModel):
    """A lender's credit check, a sign of recently sought new credit.

    Attributes:
        creditor: lender that made the inquiry.
        inquiry_date: when the inquiry was made.
    """

    creditor: str
    inquiry_date: date


class PublicRecord(RecordModel):
    """A public record on a credit report, such as a bankruptcy.

    Attributes:
        record_type: e.g. "bankruptcy_chapter_7".
        filed_date: when it was filed.
        discharged_date: when it was discharged, if it has been.
    """

    record_type: str
    filed_date: date
    discharged_date: date | None = None


class CreditReport(RecordModel):
    """A borrower's credit report from the credit bureau.

    Attributes:
        borrower_id: the borrower this report belongs to, e.g. "B-1003".
        report_date: when the bureau produced the report.
        credit_score: score from 300 to 850.
        accounts: open accounts and their monthly payments.
        hard_inquiries: recent credit checks by lenders.
        public_records: bankruptcies and similar records.
    """

    borrower_id: str
    report_date: date
    credit_score: int
    accounts: tuple[CreditAccount, ...]
    hard_inquiries: tuple[HardInquiry, ...]
    public_records: tuple[PublicRecord, ...]


class Employer(RecordModel):
    """A job the borrower holds or held; used for current and previous employers.

    Attributes:
        name: company name.
        start_date: first day of employment.
        end_date: last day of employment; None while the job is current.
        annual_salary: in dollars; the current salary, or the salary when the job ended.
    """

    name: str
    start_date: date
    end_date: date | None = None
    annual_salary: int


class EmploymentRecord(RecordModel):
    """A borrower's employment as confirmed by the employer.

    Attributes:
        borrower_id: the borrower this record belongs to, e.g. "B-1003".
        employer: the current job.
        position: job title at the current employer.
        employment_status: e.g. "active_full_time".
        income_type: e.g. "salary", "hourly".
        verified_date: when the employer confirmed the details.
        previous_employers: earlier jobs, most recent first.
        remarks: free-text notes from the verifier.
    """

    borrower_id: str
    employer: Employer
    position: str
    employment_status: str
    income_type: str
    verified_date: date
    previous_employers: tuple[Employer, ...]
    remarks: str


class PropertyValuation(RecordModel):
    """An estimated value for the property being bought.

    Attributes:
        borrower_id: the borrower buying the property, e.g. "B-1003".
        property_address: street address of the property.
        estimated_value: estimated market value, in dollars.
        confidence: the valuer's confidence, e.g. "high", "medium".
        valuation_method: e.g. "automated_valuation_model".
        valuation_date: when the valuation was made.
    """

    borrower_id: str
    property_address: str
    estimated_value: int
    confidence: str
    valuation_method: str
    valuation_date: date


class BorrowerRecords(BaseModel):
    """One borrower's three records, kept together so they travel as one value.

    Not a stored record itself, so it isn't a RecordModel; BorrowerRecordsService builds it.

    Attributes:
        credit_report: from the credit bureau.
        employment_record: as confirmed by the employer.
        property_valuation: estimated value of the property being bought.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    credit_report: CreditReport
    employment_record: EmploymentRecord
    property_valuation: PropertyValuation
