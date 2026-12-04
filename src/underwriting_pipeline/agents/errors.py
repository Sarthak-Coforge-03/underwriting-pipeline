"""Errors agents raise about their inputs, as opposed to the LLM's errors in llm.errors."""


class MissingBorrowerId(ValueError):
    """The applicant has no borrower_id, so no records can be looked up.

    Not retryable: a retry would read the same applicant. Normally the case is
    escalated before any record lookup; this is the guard if it isn't.

    Attributes:
        stage: the pipeline stage that needed the ID, e.g. "enrichment".
    """

    def __init__(self, stage: str) -> None:
        """Build the error and its message.

        Args:
            stage: the pipeline stage that needed the ID.
        """
        super().__init__(
            f"{stage}: the applicant has no borrower_id to look records up by"
        )
        self.stage = stage
