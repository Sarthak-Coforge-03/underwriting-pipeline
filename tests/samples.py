"""Hand-built sample data shared across test modules.

Mirrors data/submissions/MI-003.txt and data/mock/*/B-1003.json, so tests never read data/.
"""

from datetime import UTC, date, datetime

from underwriting_pipeline.checks.verified_figures import collect_verified_figures
from underwriting_pipeline.data_access.repositories.in_memory import InMemoryRepository
from underwriting_pipeline.models.applicant import (
    Applicant,
    ApplicantDetails,
    IntakeExtraction,
    IntakeFlag,
    IntakeFlags,
)
from underwriting_pipeline.models.attempt import AttemptRecord
from underwriting_pipeline.models.enrichment import (
    Discrepancy,
    Enrichment,
    NewDataItem,
)
from underwriting_pipeline.models.evidence import (
    DownPaymentSourceEvidence,
    DurationEvidence,
    IncomeTypeEvidence,
    NumberEvidence,
    OccupancyEvidence,
    PropertyTypeEvidence,
    TextEvidence,
)
from underwriting_pipeline.models.risk import Risk, RiskMetrics, RiskSignalFinding
from underwriting_pipeline.records.models import (
    BorrowerRecords,
    CreditAccount,
    CreditReport,
    Employer,
    EmploymentRecord,
    HardInquiry,
    PropertyValuation,
)
from underwriting_pipeline.records.services import (
    BorrowerRecordsService,
    CreditReportService,
    EmploymentService,
    ValuationService,
)
from underwriting_pipeline.rules.risk_zones import place_risk_zones
from underwriting_pipeline.rules.scorecard import score_risk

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


def build_b1003_records() -> BorrowerRecords:
    """B-1003's credit report, employment record and valuation, as in data/mock/.

    Returns:
        BorrowerRecords: score 684, debts 650 + 150, Northwind since 2026-08-04 at 92,000
        (verified 2026-11-20), property valued at 452,000.
    """
    credit_report = CreditReport(
        borrower_id="B-1003",
        report_date=date(2026, 11, 15),
        credit_score=684,
        accounts=(
            CreditAccount(
                creditor="Federal Student Aid Servicer",
                account_type="student_loan",
                balance=38400,
                monthly_payment=650,
                status="current",
            ),
            CreditAccount(
                creditor="Northbank Visa",
                account_type="credit_card",
                balance=4900,
                monthly_payment=150,
                status="current",
            ),
        ),
        hard_inquiries=(
            HardInquiry(
                creditor="Lakeside Auto Credit", inquiry_date=date(2026, 10, 8)
            ),
            HardInquiry(
                creditor="Metro Furniture Finance", inquiry_date=date(2026, 10, 21)
            ),
        ),
        public_records=(),
    )
    employment_record = EmploymentRecord(
        borrower_id="B-1003",
        employer=Employer(
            name="Northwind Logistics",
            start_date=date(2026, 8, 4),
            annual_salary=92000,
        ),
        position="Operations Analyst",
        employment_status="active_full_time",
        income_type="salary",
        verified_date=date(2026, 11, 20),
        previous_employers=(
            Employer(
                name="Contoso Freight",
                start_date=date(2022, 3, 1),
                end_date=date(2026, 7, 25),
                annual_salary=88500,
            ),
        ),
        remarks="Salary confirmed by HR. No guaranteed bonus or overtime.",
    )
    property_valuation = PropertyValuation(
        borrower_id="B-1003",
        property_address="418 Alder Lane, Springfield",
        estimated_value=452000,
        confidence="medium",
        valuation_method="automated_valuation_model",
        valuation_date=date(2026, 11, 16),
    )
    return BorrowerRecords(
        credit_report=credit_report,
        employment_record=employment_record,
        property_valuation=property_valuation,
    )


def build_mi003_applicant() -> Applicant:
    """MI-003 as intake returns it: every field, plus F1 (the tenure conflict) and F2 (the gift letter).

    Returns:
        Applicant with build_mi003_details(), no missing fields, conflict F1, pending F2.
    """
    flags = IntakeFlags(
        missing_required_fields=[],
        conflicts=[
            IntakeFlag(
                item_id="F1",
                description="Says 4 years at Northwind Logistics but also that Jordan "
                "switched jobs in August.",
            )
        ],
        pending_documents=[IntakeFlag(item_id="F2", description="Gift letter")],
    )
    return Applicant(details=build_mi003_details(), flags=flags)


def build_mi003_enrichment() -> Enrichment:
    """MI-003 as enrichment returns it: B-1003's verified figures, D1 (income) and N1 (inquiries).

    Returns:
        Enrichment with D1 income 120,000 vs 92,000 and N1 two October 2026 inquiries.
    """
    income_discrepancy = Discrepancy(
        item_id="D1",
        field_name="stated_annual_income",
        report_value="120,000 per year",
        record_value="92,000 per year",
        severity="high",
        affects="dti",
        explanation="Stated income is about 30% above the employer-confirmed salary.",
    )
    inquiries_item = NewDataItem(
        item_id="N1",
        source="credit_report",
        description="Hard inquiries from Lakeside Auto Credit (2026-10-08) and Metro "
        "Furniture Finance (2026-10-21).",
        severity="medium",
        affects="credit_score",
    )
    return Enrichment(
        verified=collect_verified_figures(build_b1003_records()),
        discrepancies=[income_discrepancy],
        new_data=[inquiries_item],
    )


def build_mi003_risk() -> Risk:
    """MI-003 as risk scoring returns it, built with the real zone and scorecard rules.

    Returns:
        Risk: metrics (684, 47.0, 94.0, None), zones refer/refer/approve/approve, signals
        income_overstated (D1) and pending_document (F2): 40 + 20 = 60, high.
    """
    metrics = RiskMetrics(
        credit_score=684,
        dti_percent=47.0,
        ltv_percent=94.0,
        years_since_bankruptcy=None,
    )
    signals = [
        RiskSignalFinding(
            signal_type="income_overstated",
            cited_item_ids=["D1"],
            reason="Stated 120,000 a year against an employer-confirmed 92,000.",
        ),
        RiskSignalFinding(
            signal_type="pending_document",
            cited_item_ids=["F2"],
            reason="The gift letter for the down payment hasn't arrived.",
        ),
    ]
    zones = place_risk_zones(metrics)
    signal_types = [signal.signal_type for signal in signals]
    return Risk(
        metrics=metrics,
        zones=zones,
        signals=signals,
        scorecard=score_risk(zones, signal_types),
    )


def build_b1003_records_service() -> BorrowerRecordsService:
    """A BorrowerRecordsService over in-memory repositories holding only B-1003's records.

    Returns:
        A service whose get_borrower_records("B-1003") returns build_b1003_records().
    """
    records = build_b1003_records()
    credit_report_repository = InMemoryRepository(
        CreditReport, {"B-1003": records.credit_report}
    )
    employment_repository = InMemoryRepository(
        EmploymentRecord, {"B-1003": records.employment_record}
    )
    valuation_repository = InMemoryRepository(
        PropertyValuation, {"B-1003": records.property_valuation}
    )
    return BorrowerRecordsService(
        credit_report_service=CreditReportService(credit_report_repository),
        employment_service=EmploymentService(employment_repository),
        valuation_service=ValuationService(valuation_repository),
    )


def build_mi003_attempts() -> list[AttemptRecord]:
    """Two finished agent steps for MI-003 with round numbers, for trace output tests.

    Returns:
        [intake: 1500 ms, 1200/900 tokens, $0.0456; enrichment: 2000 ms, 1800/600 tokens, $0.0384].
    """
    intake_attempt = AttemptRecord(
        case_id="MI-003",
        stage="intake",
        attempt_number=1,
        outcome="ok",
        error=None,
        started_at=datetime(2026, 11, 20, 9, 0, 0, tzinfo=UTC),
        duration_ms=1500,
        agent_input={"report_text": "Hi team, ..."},
        agent_output={"borrower_id": "B-1003"},
        model="claude-opus-5-5-fast",
        input_tokens=1200,
        output_tokens=900,
        cost_usd=0.0456,
    )
    enrichment_attempt = AttemptRecord(
        case_id="MI-003",
        stage="enrichment",
        attempt_number=1,
        outcome="ok",
        error=None,
        started_at=datetime(2026, 11, 20, 9, 0, 2, tzinfo=UTC),
        duration_ms=2000,
        agent_input={"applicant_details": {"borrower_id": "B-1003"}},
        agent_output={"discrepancies": []},
        model="claude-opus-5-5-fast",
        input_tokens=1800,
        output_tokens=600,
        cost_usd=0.0384,
    )
    return [intake_attempt, enrichment_attempt]
