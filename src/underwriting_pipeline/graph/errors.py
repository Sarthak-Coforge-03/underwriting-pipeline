"""Errors graph nodes raise about the case's state, as opposed to the LLM's errors in llm.errors."""


class MissingBorrowerId(ValueError):
    """The applicant has no borrower_id, so no records can be looked up.

    Not retryable: a retry would read the same applicant.

    Attributes:
        stage: the pipeline step that needed the ID, e.g. "fetch_records".
    """

    def __init__(self, stage: str) -> None:
        """Build the error and its message.

        Args:
            stage: the pipeline step that needed the ID.
        """
        super().__init__(
            f"{stage}: the applicant has no borrower_id to look records up by"
        )
        self.stage = stage
