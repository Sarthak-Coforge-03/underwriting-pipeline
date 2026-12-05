"""Copy the figures risk scoring trusts out of a borrower's records, in code."""

from datetime import date

from underwriting_pipeline.models.enrichment import VerifiedFigures
from underwriting_pipeline.records.models import BorrowerRecords, CreditReport

MONTHS_PER_YEAR = 12
# Public record types the bankruptcy rule covers; others (e.g. tax liens) don't count.
BANKRUPTCY_RECORD_TYPE_PREFIXES = ("bankruptcy", "foreclosure")


def collect_verified_figures(records: BorrowerRecords) -> VerifiedFigures:
    """Take each verified figure from the record that holds it.

    Tenure and bankruptcy recency are counted to each record's own date, not today,
    so the result is the same on every run.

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
        years_since_bankruptcy=_count_years_since_bankruptcy(records.credit_report),
    )


def _count_years_since_bankruptcy(credit_report: CreditReport) -> int | None:
    """Whole years from the most recent bankruptcy or foreclosure to the report's date.

    A discharged record counts from its discharge, since that's when it ended; one
    not yet discharged counts from its filing.

    Args:
        credit_report: the borrower's credit report.

    Returns:
        Whole years, e.g. 1 for a discharge on 2025-05-20 and a report on 2026-11-15;
        None if the report has no bankruptcy or foreclosure.
    """
    latest_event_date = None
    for public_record in credit_report.public_records:
        if not public_record.record_type.startswith(BANKRUPTCY_RECORD_TYPE_PREFIXES):
            continue
        event_date = public_record.discharged_date
        if event_date is None:
            event_date = public_record.filed_date
        if latest_event_date is None or event_date > latest_event_date:
            latest_event_date = event_date
    if latest_event_date is None:
        return None
    whole_months = _count_whole_months(latest_event_date, credit_report.report_date)
    return whole_months // MONTHS_PER_YEAR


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
