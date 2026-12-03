"""A value the LLM extracted from the report, paired with the exact quote it came from.

checks/evidence.py verifies each one in code, because intake is the only step
where numbers pass through the LLM.
"""

from typing import Literal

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


class DurationEvidence(NumberEvidence):
    """A length of time kept as stated, so the number check still finds it in the quote.

    Attributes:
        value: the amount as written, e.g. 8 for "~8 mo." (never converted to years).
        unit: "months" or "years", as the report states it.
    """

    unit: Literal["months", "years"]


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


# One subclass per category field: the Literal makes the API reject any other value.


class IncomeTypeEvidence(CategoryEvidence):
    """How the borrower is paid. Attributes: value: one of the listed income types."""

    value: Literal["salary", "hourly", "self_employed", "other"]


class PropertyTypeEvidence(CategoryEvidence):
    """What kind of property it is. Attributes: value: one of the listed property types."""

    value: Literal["single_family", "condo", "townhouse", "multi_family"]


class OccupancyEvidence(CategoryEvidence):
    """How the borrower will use the property. Attributes: value: one of the listed uses."""

    value: Literal["primary_residence", "second_home", "investment"]


class DownPaymentSourceEvidence(CategoryEvidence):
    """Where the down payment comes from. Attributes: value: one of the listed sources."""

    value: Literal["savings", "gift", "savings_and_gift", "other"]
