"""Errors the rules raise when the case lacks what a rule needs."""


class MissingRiskInput(ValueError):
    """A loan term the risk metrics need is missing from the applicant.

    Not retryable: a retry would read the same applicant.

    Attributes:
        field_name: the missing ApplicantDetails field, e.g. "loan_amount".
    """

    def __init__(self, field_name: str) -> None:
        """Build the error and its message.

        Args:
            field_name: the missing ApplicantDetails field.
        """
        super().__init__(f"risk metrics need {field_name}, but the report has none")
        self.field_name = field_name
