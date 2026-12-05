from pathlib import Path

import pytest

from tests.fakes import RecordingSleep, ScriptedLlmAdapter
from tests.samples import (
    REPORT_TEXT_MI003,
    build_b1003_records,
    build_mi003_details,
    build_mi003_extraction,
)
from underwriting_pipeline import cli
from underwriting_pipeline.config import (
    DEFAULT_CREDIT_REPORTS_DIR,
    DEFAULT_EMPLOYMENT_DIR,
    DEFAULT_SUBMISSIONS_DIR,
    DEFAULT_VALUATIONS_DIR,
    Settings,
)
from underwriting_pipeline.models.applicant import IntakeExtraction
from underwriting_pipeline.models.decision import RecommendationFindings
from underwriting_pipeline.models.enrichment import EnrichmentFindings
from underwriting_pipeline.models.risk import RiskSignalFindings
from underwriting_pipeline.telemetry.otel import build_tracer_provider

CASE_IDS = ["MI-001", "MI-003"]
BORROWER_ID = "B-1003"
SUMMARY_HEADING = "Run summary"
CASE_ID_PREFIX = "MI-"


def _build_scripted_llm(settings: Settings) -> ScriptedLlmAdapter:
    """Stand in for build_llm_adapter: intake finds B-1003, no findings or signals, then a refer.

    Args:
        settings: the loaded settings; ignored, as the replies are fixed.

    Returns:
        A ScriptedLlmAdapter with one reply for each agent's output model.
    """
    return ScriptedLlmAdapter(
        {
            IntakeExtraction: build_mi003_extraction(build_mi003_details()),
            EnrichmentFindings: EnrichmentFindings(discrepancies=[], new_data=[]),
            RiskSignalFindings: RiskSignalFindings(signals=[]),
            RecommendationFindings: RecommendationFindings(
                outcome="refer",
                reasons=["Credit score 684 is in the refer zone (620–699)"],
            ),
        }
    )


@pytest.fixture
def cli_project(project_folder: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The project folder with MI-001 and MI-003 reports, B-1003's records and a scripted LLM.

    OpenTelemetry writes through a local provider, so the process-wide one is never set.
    """
    for case_id in CASE_IDS:
        report_file = project_folder / DEFAULT_SUBMISSIONS_DIR / f"{case_id}.txt"
        report_file.write_text(REPORT_TEXT_MI003)

    records = build_b1003_records()
    record_json_by_folder = {
        DEFAULT_CREDIT_REPORTS_DIR: records.credit_report.model_dump_json(),
        DEFAULT_EMPLOYMENT_DIR: records.employment_record.model_dump_json(),
        DEFAULT_VALUATIONS_DIR: records.property_valuation.model_dump_json(),
    }
    for records_folder, record_json in record_json_by_folder.items():
        record_file = project_folder / records_folder / f"{BORROWER_ID}.json"
        record_file.write_text(record_json)

    monkeypatch.setattr(cli, "build_llm_adapter", _build_scripted_llm)
    monkeypatch.setattr(cli, "configure_telemetry", build_tracer_provider)
    return project_folder


def _list_written_files(project_folder: Path) -> list[str]:
    """List the files a run wrote under cases/ and traces/, relative to the project folder.

    Args:
        project_folder: the test's project folder.

    Returns:
        Sorted POSIX paths, e.g. ["cases/MI-003.json", "traces/MI-003.jsonl"].
    """
    written_files = []
    for output_folder_name in ["cases", "traces"]:
        for written_file in (project_folder / output_folder_name).iterdir():
            written_files.append(written_file.relative_to(project_folder).as_posix())
    return sorted(written_files)


def _read_summary_case_ids(printed_output: str) -> list[str]:
    """Read the case IDs from the summary table printed after the "Run summary" line.

    Args:
        printed_output: everything the CLI printed.

    Returns:
        The case ID of each summary row, in printed order.
    """
    summary_text = printed_output.split(SUMMARY_HEADING)[1]
    case_ids = []
    for line in summary_text.splitlines():
        if line.startswith(CASE_ID_PREFIX):
            case_ids.append(line.split()[0])
    return case_ids


def test_cli_run_writes_case_record_trace_records_and_spans(cli_project: Path) -> None:
    """`run MI-003` exits 0 and writes cases/MI-003.json, traces/MI-003.jsonl and traces/otel.jsonl."""
    exit_code = cli.main(["run", "MI-003"])

    assert {
        "exit_code": exit_code,
        "written_files": _list_written_files(cli_project),
    } == {
        "exit_code": 0,
        "written_files": [
            "cases/MI-003.json",
            "traces/MI-003.jsonl",
            "traces/otel.jsonl",
        ],
    }


def test_cli_run_all_summarises_every_case_in_order(
    cli_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`run-all` over MI-001 and MI-003 prints a summary with one row each, in case ID order."""
    cli.main(["run-all"])

    printed_output = capsys.readouterr().out
    assert _read_summary_case_ids(printed_output) == ["MI-001", "MI-003"]


def test_cli_run_all_fault_escalates_every_case_at_that_stage(
    cli_project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """FAULT=risk_scoring:timeout: each case waits 1s, 2s, then escalates to a code REFER; exit 0."""
    monkeypatch.setenv("FAULT", "risk_scoring:timeout")
    monkeypatch.setattr(cli.time, "sleep", RecordingSleep())

    exit_code = cli.main(["run-all"])

    printed_lines = capsys.readouterr().out.splitlines()
    expected_lines = [
        "Fault injected: risk_scoring timeout, every case",
        "Case MI-001: escalated",
        "Waiting 1s before retrying…",
        "Waiting 2s before retrying…",
        "Case MI-003: escalated",
        "Decision: REFER (set by code_escalation)",
    ]
    missing_lines = []
    for expected_line in expected_lines:
        if expected_line not in printed_lines:
            missing_lines.append(expected_line)
    assert {"exit_code": exit_code, "missing_lines": missing_lines} == {
        "exit_code": 0,
        "missing_lines": [],
    }
