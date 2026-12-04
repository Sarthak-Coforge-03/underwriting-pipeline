from tests.samples import build_mi003_attempts
from underwriting_pipeline.report.trace_table import format_trace_table


def test_trace_table_ends_with_totals_of_duration_tokens_and_cost() -> None:
    """MI-003's intake + enrichment steps total 3500 ms, 3000 / 1500 tokens and $0.0840."""
    attempts = build_mi003_attempts()

    trace_table = format_trace_table(attempts)

    total_line = trace_table.splitlines()[-1]
    assert total_line.split() == ["TOTAL", "3500", "3000", "1500", "0.0840"]
