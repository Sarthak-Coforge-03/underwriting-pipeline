"""Errors raised when a submission can't be used."""


class InvalidSubmission(ValueError):
    """The submission exists but can't go through the pipeline, e.g. it's ambiguous or empty.

    Not retryable: the file itself has to be fixed.

    Attributes:
        case_id: the case whose submission was rejected, e.g. "MI-003".
        reason: what's wrong, in words an underwriter can act on.
    """

    def __init__(self, case_id: str, reason: str) -> None:
        """Build the error and its message.

        Args:
            case_id: the case whose submission was rejected.
            reason: what's wrong, e.g. "both MI-003.txt and MI-003.md exist".
        """
        super().__init__(f"Invalid submission {case_id}: {reason}")
        self.case_id = case_id
        self.reason = reason
