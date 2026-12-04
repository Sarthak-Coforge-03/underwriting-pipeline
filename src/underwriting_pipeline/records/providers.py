"""Cached getters returning one shared repository and service per source for the process.

Built on first use from get_settings(), the way you'd reuse one REST client.
Tests clear a getter's cache with get_<name>.cache_clear().
"""

from functools import lru_cache

from underwriting_pipeline.config import get_settings
from underwriting_pipeline.data_access.repositories.base import Repository
from underwriting_pipeline.data_access.repositories.json_file import JsonFileRepository
from underwriting_pipeline.records.models import (
    CreditReport,
    EmploymentRecord,
    PropertyValuation,
)
from underwriting_pipeline.records.services import (
    BorrowerRecordsService,
    CreditReportService,
    EmploymentService,
    ValuationService,
)


@lru_cache(maxsize=1)
def get_credit_report_repository() -> Repository[CreditReport]:
    """Return the process-wide credit report repository, over the configured folder.

    Returns:
        The same JsonFileRepository over settings.credit_reports_dir on every call.
    """
    return JsonFileRepository(CreditReport, get_settings().credit_reports_dir)


@lru_cache(maxsize=1)
def get_employment_repository() -> Repository[EmploymentRecord]:
    """Return the process-wide employment record repository, over the configured folder.

    Returns:
        The same JsonFileRepository over settings.employment_dir on every call.
    """
    return JsonFileRepository(EmploymentRecord, get_settings().employment_dir)


@lru_cache(maxsize=1)
def get_valuation_repository() -> Repository[PropertyValuation]:
    """Return the process-wide property valuation repository, over the configured folder.

    Returns:
        The same JsonFileRepository over settings.valuations_dir on every call.
    """
    return JsonFileRepository(PropertyValuation, get_settings().valuations_dir)


@lru_cache(maxsize=1)
def get_credit_report_service() -> CreditReportService:
    """Return the process-wide credit report service.

    Returns:
        The same CreditReportService, over get_credit_report_repository(), on every call.
    """
    return CreditReportService(get_credit_report_repository())


@lru_cache(maxsize=1)
def get_employment_service() -> EmploymentService:
    """Return the process-wide employment service.

    Returns:
        The same EmploymentService, over get_employment_repository(), on every call.
    """
    return EmploymentService(get_employment_repository())


@lru_cache(maxsize=1)
def get_valuation_service() -> ValuationService:
    """Return the process-wide valuation service.

    Returns:
        The same ValuationService, over get_valuation_repository(), on every call.
    """
    return ValuationService(get_valuation_repository())


@lru_cache(maxsize=1)
def get_borrower_records_service() -> BorrowerRecordsService:
    """Return the process-wide service that gets all three of a borrower's records at once.

    Returns:
        The same BorrowerRecordsService, over the three services above, on every call.
    """
    return BorrowerRecordsService(
        credit_report_service=get_credit_report_service(),
        employment_service=get_employment_service(),
        valuation_service=get_valuation_service(),
    )
