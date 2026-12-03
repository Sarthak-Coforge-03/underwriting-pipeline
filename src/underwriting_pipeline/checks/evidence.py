"""The evidence check: every extracted value must be backed, verbatim, by the report.

Called by intake_agent right after Claude replies; any problem found makes that
attempt invalid (InvalidAgentOutput), so no unbacked number reaches later steps.
"""

import re
from collections.abc import Mapping

from pydantic import BaseModel, ConfigDict

from underwriting_pipeline.models.evidence import (
    Evidence,
    NumberEvidence,
    TextEvidence,
)

# A number as reports write it: "120,000", "2,800", "3.5", "690", optionally "60k".
NUMBER_PATTERN = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*([kK])?")
K_SUFFIX_MULTIPLIER = 1000
WHITESPACE_PATTERN = re.compile(r"\s+")


class EvidenceProblem(BaseModel):
    """One extracted value that the report doesn't back.

    Attributes:
        field_name: the field whose evidence failed, e.g. "stated_annual_income".
        problem: what failed, e.g. 'quote "$95,000" is not in the report'.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    field_name: str
    problem: str


def find_evidence_problems(
    evidence_by_field: Mapping[str, Evidence], report_text: str
) -> list[EvidenceProblem]:
    """Check each field's quote is in the report and its value is in its quote.

    Args:
        evidence_by_field: each extracted field's evidence, keyed by field name.
        report_text: the underwriter's report, exactly as submitted.

    Returns:
        One EvidenceProblem per failing field, in field order; empty if all are backed.
    """
    normalized_report = _collapse_whitespace(report_text)
    problems = []
    for field_name, evidence in evidence_by_field.items():
        problem = _find_quote_problem(evidence, normalized_report)
        if problem is None:
            problem = _find_value_problem(evidence)
        if problem is not None:
            problems.append(EvidenceProblem(field_name=field_name, problem=problem))
    return problems


def _find_quote_problem(evidence: Evidence, normalized_report: str) -> str | None:
    """Check the quote appears verbatim in the report, ignoring line breaks and spacing.

    Args:
        evidence: the field's evidence.
        normalized_report: the report with whitespace collapsed to single spaces.

    Returns:
        The problem, or None if the quote is in the report.
    """
    if _collapse_whitespace(evidence.quote) in normalized_report:
        return None
    return f'quote "{evidence.quote}" is not in the report'


def _find_value_problem(evidence: Evidence) -> str | None:
    """Check the value appears in its quote, in the way its evidence kind requires.

    Args:
        evidence: the field's evidence; CategoryEvidence has no value check.

    Returns:
        The problem, or None if the value is backed (always None for a category).
    """
    if isinstance(evidence, NumberEvidence):
        return _find_number_problem(evidence)
    if isinstance(evidence, TextEvidence):
        return _find_text_problem(evidence)
    return None


def _find_number_problem(evidence: NumberEvidence) -> str | None:
    """Check the number equals one of the numbers written in the quote.

    Args:
        evidence: a number and its quote, e.g. 60000 and "inc $60k/yr".

    Returns:
        The problem, or None if the number is in the quote.
    """
    if evidence.value in _read_numbers(evidence.quote):
        return None
    return f'{evidence.value:g} is not in its quote "{evidence.quote}"'


def _find_text_problem(evidence: TextEvidence) -> str | None:
    """Check the text appears in the quote, ignoring case and extra whitespace.

    Args:
        evidence: a text value and its quote, e.g. "B-1003" and "borrower ID B-1003".

    Returns:
        The problem, or None if the text is in the quote.
    """
    normalized_value = _collapse_whitespace(evidence.value).casefold()
    normalized_quote = _collapse_whitespace(evidence.quote).casefold()
    if normalized_value in normalized_quote:
        return None
    return f'"{evidence.value}" is not in its quote "{evidence.quote}"'


def _read_numbers(text: str) -> list[float]:
    """Read every number written in the text, as reports write them.

    Args:
        text: e.g. "price 310,000 / loan 300,700" or "inc $60k/yr".

    Returns:
        The numbers in order, commas removed and "k" multiplied out, e.g. [310000.0, 300700.0].
    """
    numbers = []
    for match in NUMBER_PATTERN.finditer(text):
        number = float(match.group(1).replace(",", ""))
        has_k_suffix = match.group(2) is not None
        if has_k_suffix:
            number = number * K_SUFFIX_MULTIPLIER
        numbers.append(number)
    return numbers


def _collapse_whitespace(text: str) -> str:
    """Replace every run of spaces, tabs and line breaks with one space, and trim the ends.

    Args:
        text: any text.

    Returns:
        The text with single spaces, e.g. "single-family\\nplace" -> "single-family place".
    """
    return WHITESPACE_PATTERN.sub(" ", text).strip()
