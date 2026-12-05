from datetime import UTC, datetime, timedelta

from tests.samples import build_mi003_attempts
from underwriting_pipeline.models.attempt import AttemptRecord
from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.models.decision import Decision
from underwriting_pipeline.report.run_summary import format_run_summary

CASE_STARTED_AT = datetime(2026, 11, 20, 9, 0, 0, tzinfo=UTC)


def _build_finished_case(
    case_id: str, attempts: list[AttemptRecord], latency: timedelta
) -> CaseState:
    """Build a completed case that ran for `latency` with the given trace records.

    Args:
        case_id: the case, e.g. "MI-003".
        attempts: its trace records.
        latency: wall-clock time from start to finish.

    Returns:
        A CaseState with status "completed" and Claude's refer, started at CASE_STARTED_AT.
    """
    return CaseState(
        case_id=case_id,
        status="completed",
        report_text="Hi team, ...",
        started_at=CASE_STARTED_AT,
        finished_at=CASE_STARTED_AT + latency,
        attempts=attempts,
        decision=Decision(
            outcome="refer",
            reasons=["Credit score 684 is in the refer zone (620–699)"],
            premium_tier=None,
            decided_by="llm",
        ),
    )


def _find_line_starting_with(table: str, first_word: str) -> str:
    """Return the table's line whose first word is first_word.

    Args:
        table: the formatted table.
        first_word: e.g. a case ID or "TOTAL".

    Returns:
        That line.

    Raises:
        LookupError: if no line starts with first_word.
    """
    for line in table.splitlines():
        if line.split()[0] == first_word:
            return line
    raise LookupError(f"no line starts with {first_word!r}")


def test_run_summary_case_row_shows_decision_attempts_latency_tokens_and_cost() -> None:
    """MI-003, Claude's refer, ran 5 s with 2 attempts: 5000 ms, 3000 / 1500 tokens, $0.0840."""
    mi003_case = _build_finished_case(
        "MI-003", build_mi003_attempts(), timedelta(seconds=5)
    )

    run_summary = format_run_summary([mi003_case])

    mi003_line = _find_line_starting_with(run_summary, "MI-003")
    assert mi003_line.split() == [
        "MI-003",
        "completed",
        "refer",
        "llm",
        "2",
        "5000",
        "3000",
        "1500",
        "0.0840",
    ]


def _build_two_cases() -> list[CaseState]:
    """MI-001 (2 s, intake only) and MI-003 (5 s, intake and enrichment).

    Returns:
        The two finished cases, MI-001 first.
    """
    mi003_attempts = build_mi003_attempts()
    mi001_intake_attempt = mi003_attempts[0].model_copy(update={"case_id": "MI-001"})
    return [
        _build_finished_case("MI-001", [mi001_intake_attempt], timedelta(seconds=2)),
        _build_finished_case("MI-003", mi003_attempts, timedelta(seconds=5)),
    ]


def test_run_summary_total_row_sums_cases() -> None:
    """MI-003 (5 s, 2 attempts) + MI-001 (2 s, 1): 3 attempts, 7000 ms, 4200 / 2400, $0.1296."""
    run_summary = format_run_summary(_build_two_cases())

    total_line = _find_line_starting_with(run_summary, "TOTAL")
    assert total_line.split() == ["TOTAL", "3", "7000", "4200", "2400", "0.1296"]


def test_run_summary_average_row_divides_total_by_case_count() -> None:
    """The same two cases average 1.5 attempts, 3500 ms, 2100 / 1200 tokens, $0.0648."""
    run_summary = format_run_summary(_build_two_cases())

    average_line = _find_line_starting_with(run_summary, "AVERAGE")
    assert average_line.split() == ["AVERAGE", "1.5", "3500", "2100", "1200", "0.0648"]


def test_run_summary_ends_with_per_thousand_cases_projection() -> None:
    """An average of $0.0648 and 3500 ms projects to $64.80 and 0.97 h per 1,000 cases."""
    run_summary = format_run_summary(_build_two_cases())

    last_line = run_summary.splitlines()[-1]
    assert last_line == "Per 1,000 cases: $64.80, 0.97 h run one after another"
