"""The base class every repository extends, whatever its storage (JSON, SQL, memory)."""

import re
from abc import ABC, abstractmethod

from underwriting_pipeline.data_access.errors import InvalidRecordId, RecordNotFound
from underwriting_pipeline.data_access.models import RecordModel

# Letters, digits and "-" only, e.g. "B-1003". Rules out "/" and "..", so an ID
# can never point outside a storage folder.
RECORD_ID_PATTERN = re.compile(r"^[A-Za-z0-9-]+$")


class Repository[RecordT: RecordModel](ABC):
    """Looks up records of one type by ID.

    get() holds the rules every storage shares: check the ID, then raise
    RecordNotFound when nothing is there. A subclass only implements _find(),
    the one storage-specific step, so all storages behave the same.

    Attributes:
        record_model: the model class this repository returns, e.g. CreditReport.
    """

    def __init__(self, record_model: type[RecordT]) -> None:
        """Set the record type this repository holds.

        Args:
            record_model: the model class to return, e.g. CreditReport.
        """
        self.record_model = record_model

    def get(self, record_id: str) -> RecordT:
        """Return the record with this ID.

        Args:
            record_id: the record's ID, e.g. a borrower ID like "B-1003".

        Returns:
            The record, as its frozen model.

        Raises:
            InvalidRecordId: if the ID has characters other than letters, digits and "-".
            RecordNotFound: if no record exists for the ID.
        """
        if not RECORD_ID_PATTERN.fullmatch(record_id):
            raise InvalidRecordId(record_id)
        record = self._find(record_id)
        if record is None:
            raise RecordNotFound(self.record_model.__name__, record_id)
        return record

    @abstractmethod
    def _find(self, record_id: str) -> RecordT | None:
        """Fetch the record from storage.

        Args:
            record_id: an ID already checked against RECORD_ID_PATTERN.

        Returns:
            The record, or None if storage has none for this ID.
        """
