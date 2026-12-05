from datetime import date

import pytest

from tests.samples import build_b1003_records
from underwriting_pipeline.checks.verified_figures import collect_verified_figures
from underwriting_pipeline.records.models import PublicRecord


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
        "years_since_bankruptcy": None,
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


@pytest.mark.parametrize(
    ("public_records", "expected_years"),
    [
        pytest.param(
            (
                PublicRecord(
                    record_type="bankruptcy_chapter_7",
                    filed_date=date(2025, 1, 14),
                    discharged_date=date(2025, 5, 20),
                ),
            ),
            1,
            id="discharged_counts_from_discharge",
        ),
        pytest.param(
            (
                PublicRecord(
                    record_type="bankruptcy_chapter_13", filed_date=date(2022, 3, 1)
                ),
            ),
            4,
            id="not_discharged_counts_from_filing",
        ),
        pytest.param(
            (
                PublicRecord(
                    record_type="bankruptcy_chapter_7",
                    filed_date=date(2019, 9, 1),
                    discharged_date=date(2020, 2, 1),
                ),
                PublicRecord(record_type="foreclosure", filed_date=date(2015, 6, 1)),
                PublicRecord(record_type="tax_lien", filed_date=date(2026, 1, 5)),
            ),
            6,
            id="latest_of_several_ignoring_tax_lien",
        ),
    ],
)
def test_collect_verified_figures_years_since_bankruptcy(
    public_records: tuple[PublicRecord, ...], expected_years: int
) -> None:
    """Whole years to the report date (2026-11-15) from the latest bankruptcy or foreclosure.

    Counts from the discharge date, else the filing date; other record types are ignored.
    """
    records = build_b1003_records()
    credit_report = records.credit_report.model_copy(
        update={"public_records": public_records}
    )
    records = records.model_copy(update={"credit_report": credit_report})

    verified = collect_verified_figures(records)

    assert verified.years_since_bankruptcy == expected_years
