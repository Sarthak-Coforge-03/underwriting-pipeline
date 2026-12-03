"""A value the LLM extracted from the report, paired with the exact quote it came from.

checks/evidence.py verifies each one in code, because intake is the only step
where numbers pass through the LLM (plan.md §5).
"""

from pydantic import BaseModel, ConfigDict


class Evidence(BaseModel):
    """Base for every extracted value: the verbatim report text that backs it.

    Attributes:
        quote: the exact words from the report, e.g. "$120,000/year".
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    quote: str


class NumberEvidence(Evidence):
    """A number the report states; the check requires it to appear in the quote.

    Attributes:
        value: the number as stated, e.g. 120000 for "$120,000/year" or 60000 for "$60k".
    """

    value: float


class TextEvidence(Evidence):
    """Text copied from the report (a name, an ID, an address); must appear in the quote.

    Attributes:
        value: the text, e.g. "B-1003"; matched ignoring case and extra whitespace.
    """

    value: str


class CategoryEvidence(Evidence):
    """A fixed category the LLM chose from the report's wording; only the quote is checked.

    Attributes:
        value: the category, e.g. "primary_residence" for the quote "owner-occ.".
    """

    value: str
