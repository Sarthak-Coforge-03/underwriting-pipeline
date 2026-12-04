from datetime import date

from tests.samples import build_b1003_records
from underwriting_pipeline.checks.verified_figures import collect_verified_figures


def test_collect_verified_figures_b1003_copies_figures_from_records() -> None:
    """B-1003: score 684, debts 800 (650 + 150), income 92,000 at Northwind for 3 months, value 452,000."""
    records = build_b1003_records()

    verified = collect_verified_figures(records)

    assert verified.model_dump() == {
        "credit_score": 684,
        "monthly_debt_payments": 800,
        "annual_income": 92000,
        "current_employer": "Northwind Logistics",
        "months_at_current_employer": 3,
        "estimated_property_value": 452000,
    }


def test_collect_verified_figures_tenure_does_not_round_up() -> None:
    """Started 2026-08-04 and verified 2026-11-03, a day short of 3 months, gives 2 months."""
    records = build_b1003_records()
    employment_record = records.employment_record.model_copy(
        update={"verified_date": date(2026, 11, 3)}
    )
    records = records.model_copy(update={"employment_record": employment_record})

    verified = collect_verified_figures(records)

    assert verified.months_at_current_employer == 2
