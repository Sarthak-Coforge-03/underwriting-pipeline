"""Repository over records held in a dict; used by tests instead of files."""

from underwriting_pipeline.data_access.models import RecordModel
from underwriting_pipeline.data_access.repositories.base import Repository


class InMemoryRepository[RecordT: RecordModel](Repository[RecordT]):
    """Looks records up in a dict built in code.

    Attributes:
        record_by_id: each record, keyed by its ID.
    """

    def __init__(
        self, record_model: type[RecordT], record_by_id: dict[str, RecordT]
    ) -> None:
        """Store the records.

        Args:
            record_model: the model class of the records, e.g. CreditReport.
            record_by_id: each record, keyed by its ID, e.g. {"B-1003": credit_report}.
        """
        super().__init__(record_model)
        self.record_by_id = record_by_id

    def _find(self, record_id: str) -> RecordT | None:
        """Look the ID up in the dict.

        Args:
            record_id: an ID already checked by Repository.get.

        Returns:
            The record, or None if the dict has no entry for the ID.
        """
        return self.record_by_id.get(record_id)
