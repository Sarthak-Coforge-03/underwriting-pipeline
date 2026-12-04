"""Copy the figures risk scoring trusts out of a borrower's records, in code."""

from datetime import date

from underwriting_pipeline.models.enrichment import VerifiedFigures
from underwriting_pipeline.records.models import BorrowerRecords, CreditReport

MONTHS_PER_YEAR = 12


def collect_verified_figures(records: BorrowerRecords) -> VerifiedFigures:
    """Take each verified figure from the record that holds it.

    Tenure is counted to the employment record's verified_date, not today, so the
    result is the same on every run.

    Args:
        records: the borrower's credit report, employment record and valuation.

    Returns:
        VerifiedFigures with every field copied or derived from the records.
    """
    employer = records.employment_record.employer
    return VerifiedFigures(
        credit_score=records.credit_report.credit_score,
        monthly_debt_payments=_sum_monthly_debt_payments(records.credit_report),
        annual_income=employer.annual_salary,
        current_employer=employer.name,
        months_at_current_employer=_count_whole_months(
            employer.start_date, records.employment_record.verified_date
        ),
        estimated_property_value=records.property_valuation.estimated_value,
    )


def _sum_monthly_debt_payments(credit_report: CreditReport) -> int:
    """Add up the required monthly payment of every account on the report.

    Args:
        credit_report: the borrower's credit report.

    Returns:
        Total monthly payments in dollars; 0 if there are no accounts.
    """
    total_payments = 0
    for account in credit_report.accounts:
        total_payments += account.monthly_payment
    return total_payments


def _count_whole_months(start_date: date, end_date: date) -> int:
    """Count complete months between two dates; a partial month doesn't count.

    Args:
        start_date: the first day, e.g. 2026-08-04.
        end_date: the day to count to, e.g. 2026-11-20 (gives 3).

    Returns:
        Whole months elapsed; 2026-08-04 to 2026-11-03 gives 2, not 3.
    """
    months = (end_date.year - start_date.year) * MONTHS_PER_YEAR
    months += end_date.month - start_date.month
    is_month_incomplete = end_date.day < start_date.day
    if is_month_incomplete:
        months -= 1
    return months
