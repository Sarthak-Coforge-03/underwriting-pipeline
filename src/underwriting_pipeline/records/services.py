"""One service per record source; what agents call to get a borrower's records.

Agents depend on these, not on storage, so source-specific rules can be added
here later without touching agents or repositories.
"""

from underwriting_pipeline.data_access.repositories.base import Repository
from underwriting_pipeline.records.models import (
    CreditReport,
    EmploymentRecord,
    PropertyValuation,
)


class CreditReportService:
    """Gets borrowers' credit reports.

    Attributes:
        repository: where the credit reports are stored.
    """

    def __init__(self, repository: Repository[CreditReport]) -> None:
        """Set the storage to read from.

        Args:
            repository: credit report storage, e.g. a JsonFileRepository or InMemoryRepository.
        """
        self.repository = repository

    def get_credit_report(self, borrower_id: str) -> CreditReport:
        """Return the borrower's credit report.

        Args:
            borrower_id: the borrower's ID, e.g. "B-1003".

        Returns:
            The borrower's CreditReport.

        Raises:
            InvalidRecordId: if borrower_id has characters other than letters, digits and "-".
            RecordNotFound: if the borrower has no credit report.
        """
        return self.repository.get(borrower_id)


class EmploymentService:
    """Gets borrowers' employment records.

    Attributes:
        repository: where the employment records are stored.
    """

    def __init__(self, repository: Repository[EmploymentRecord]) -> None:
        """Set the storage to read from.

        Args:
            repository: employment record storage, e.g. a JsonFileRepository or InMemoryRepository.
        """
        self.repository = repository

    def get_employment_record(self, borrower_id: str) -> EmploymentRecord:
        """Return the borrower's employment record.

        Args:
            borrower_id: the borrower's ID, e.g. "B-1003".

        Returns:
            The borrower's EmploymentRecord.

        Raises:
            InvalidRecordId: if borrower_id has characters other than letters, digits and "-".
            RecordNotFound: if the borrower has no employment record.
        """
        return self.repository.get(borrower_id)


class ValuationService:
    """Gets valuations of the properties borrowers are buying.

    Attributes:
        repository: where the property valuations are stored.
    """

    def __init__(self, repository: Repository[PropertyValuation]) -> None:
        """Set the storage to read from.

        Args:
            repository: valuation storage, e.g. a JsonFileRepository or InMemoryRepository.
        """
        self.repository = repository

    def get_property_valuation(self, borrower_id: str) -> PropertyValuation:
        """Return the valuation of the property the borrower is buying.

        Args:
            borrower_id: the borrower's ID, e.g. "B-1003".

        Returns:
            The borrower's PropertyValuation.

        Raises:
            InvalidRecordId: if borrower_id has characters other than letters, digits and "-".
            RecordNotFound: if the borrower has no valuation.
        """
        return self.repository.get(borrower_id)
