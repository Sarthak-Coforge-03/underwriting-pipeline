"""Errors raised when looking up records."""


class RecordNotFound(LookupError):
    """No record of the requested type exists for this ID.

    Not retryable: the data is missing, so a retry would fail the same way.

    Attributes:
        record_type: name of the record model, e.g. "CreditReport".
        record_id: the ID that was looked up, e.g. "B-9999".
    """

    def __init__(self, record_type: str, record_id: str) -> None:
        """Build the error and its message.

        Args:
            record_type: name of the record model, e.g. "CreditReport".
            record_id: the ID that was looked up.
        """
        super().__init__(f"No {record_type} found for {record_id}")
        self.record_type = record_type
        self.record_id = record_id


class InvalidRecordId(ValueError):
    """The ID has characters that aren't allowed, such as "/" or "..".

    Attributes:
        record_id: the rejected ID.
    """

    def __init__(self, record_id: str) -> None:
        """Build the error and its message.

        Args:
            record_id: the rejected ID.
        """
        super().__init__(
            f"Invalid record ID {record_id!r}: only letters, digits and '-' are allowed"
        )
        self.record_id = record_id
