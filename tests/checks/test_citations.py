import pytest

from underwriting_pipeline.checks.citations import find_citation_problems
from underwriting_pipeline.models.risk import RiskSignalFinding

KNOWN_ITEM_IDS = {"F1", "F2", "D1", "N1"}


@pytest.mark.parametrize(
    ("signals", "expected_problems"),
    [
        pytest.param(
            [
                RiskSignalFinding(
                    signal_type="income_overstated",
                    cited_item_ids=["D1"],
                    reason="Stated 120,000 against a verified 92,000.",
                ),
                RiskSignalFinding(
                    signal_type="pending_document",
                    cited_item_ids=["F2"],
                    reason="The gift letter hasn't arrived.",
                ),
            ],
            [],
            id="valid",
        ),
        pytest.param(
            [
                RiskSignalFinding(
                    signal_type="income_overstated",
                    cited_item_ids=["D1", "D9"],
                    reason="Stated 120,000 against a verified 92,000.",
                ),
            ],
            ["income_overstated cites unknown item D9"],
            id="unknown_id",
        ),
        pytest.param(
            [
                RiskSignalFinding(
                    signal_type="recent_job_change",
                    cited_item_ids=[],
                    reason="Started at Northwind in August.",
                ),
            ],
            ["recent_job_change cites no items"],
            id="no_citations",
        ),
    ],
)
def test_find_citation_problems(
    signals: list[RiskSignalFinding], expected_problems: list[str]
) -> None:
    """Known items F1, F2, D1, N1: a signal citing none, or citing D9, is a problem."""
    problems = find_citation_problems(signals, KNOWN_ITEM_IDS)

    assert problems == expected_problems
