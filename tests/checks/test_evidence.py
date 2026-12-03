import pytest

from underwriting_pipeline.checks.evidence import (
    EvidenceProblem,
    find_evidence_problems,
)
from underwriting_pipeline.models.evidence import (
    CategoryEvidence,
    Evidence,
    NumberEvidence,
    TextEvidence,
)

# MI-003-style text; "single-family\nplace" crosses a line break on purpose.
REPORT_TEXT = (
    "Sending over a new MI request for Jordan Ellis (borrower ID B-1003).\n"
    "A single-family\nplace at 418 Alder Lane. It will be Jordan's primary residence.\n"
    "States income of $120,000/year, salaried. Partner side job: inc $60k/yr.\n"
)


@pytest.mark.parametrize(
    "evidence",
    [
        NumberEvidence(value=120000, quote="$120,000/year"),
        NumberEvidence(value=60000, quote="inc $60k/yr"),
        TextEvidence(value="B-1003", quote="borrower ID B-1003"),
        TextEvidence(value="single-family place", quote="single-family place"),
        CategoryEvidence(value="primary_residence", quote="primary residence"),
    ],
    ids=[
        "number_with_commas",
        "number_with_k",
        "text",
        "across_line_break",
        "category",
    ],
)
def test_find_evidence_problems_backed_value_returns_no_problems(
    evidence: Evidence,
) -> None:
    """A quote found in the report that contains its value passes, for every evidence kind."""
    problems = find_evidence_problems({"field": evidence}, REPORT_TEXT)

    assert problems == []


def test_find_evidence_problems_quote_not_in_report_reports_field() -> None:
    """A paraphrased quote ("$120,000 per year") isn't verbatim in the report, so it is reported."""
    evidence_by_field = {
        "stated_annual_income": NumberEvidence(value=120000, quote="$120,000 per year")
    }

    problems = find_evidence_problems(evidence_by_field, REPORT_TEXT)

    assert [problem.field_name for problem in problems] == ["stated_annual_income"]


def test_find_evidence_problems_number_not_in_quote_reports_field() -> None:
    """Value 92000 with quote "$120,000/year" is reported: the number isn't in its quote."""
    evidence_by_field = {
        "stated_annual_income": NumberEvidence(value=92000, quote="$120,000/year")
    }

    problems = find_evidence_problems(evidence_by_field, REPORT_TEXT)

    assert [problem.field_name for problem in problems] == ["stated_annual_income"]


def test_find_evidence_problems_text_not_in_quote_reports_field() -> None:
    """Value "B-1004" with quote "borrower ID B-1003" is reported: the text isn't in its quote."""
    evidence_by_field = {
        "borrower_id": TextEvidence(value="B-1004", quote="borrower ID B-1003")
    }

    problems = find_evidence_problems(evidence_by_field, REPORT_TEXT)

    assert problems == [
        EvidenceProblem(
            field_name="borrower_id",
            problem='"B-1004" is not in its quote "borrower ID B-1003"',
        )
    ]
