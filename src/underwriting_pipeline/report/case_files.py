"""Writes a finished case to disk: the whole case record, and its trace records one per line."""

from pathlib import Path

from underwriting_pipeline.models.case_state import CaseState

JSON_INDENT = 2


def write_case_files(
    final_state: CaseState, cases_dir: Path, traces_dir: Path
) -> dict[str, Path]:
    """Save the case record as <case_id>.json and its trace records as <case_id>.jsonl.

    Args:
        final_state: the case as run_case returned it.
        cases_dir: folder for case records, e.g. settings.cases_dir; created if missing.
        traces_dir: folder for trace records, e.g. settings.traces_dir; created if missing.

    Returns:
        {"case_file": path of the case record, "trace_file": path of the trace records}.

    Side effects:
        Creates the folders if needed and overwrites both files.
    """
    cases_dir.mkdir(parents=True, exist_ok=True)
    traces_dir.mkdir(parents=True, exist_ok=True)

    case_file = cases_dir / f"{final_state.case_id}.json"
    case_file.write_text(final_state.model_dump_json(indent=JSON_INDENT))

    trace_file = traces_dir / f"{final_state.case_id}.jsonl"
    trace_lines = []
    for attempt in final_state.attempts:
        trace_lines.append(attempt.model_dump_json() + "\n")
    trace_file.write_text("".join(trace_lines))

    return {"case_file": case_file, "trace_file": trace_file}
