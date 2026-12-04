"""Command line entry point: `underwriting-pipeline run MI-003` runs one case end to end."""

import argparse
from datetime import UTC, datetime

from opentelemetry.trace import Tracer

from underwriting_pipeline.config import Settings, get_settings
from underwriting_pipeline.graph.build import run_case
from underwriting_pipeline.graph.context import PipelineContext
from underwriting_pipeline.llm.factory import build_llm_adapter
from underwriting_pipeline.records.providers import get_borrower_records_service
from underwriting_pipeline.report.case_files import write_case_files
from underwriting_pipeline.report.trace_table import format_trace_table
from underwriting_pipeline.submissions.providers import get_submission_service
from underwriting_pipeline.telemetry.langsmith import langsmith_tracing
from underwriting_pipeline.telemetry.otel import TRACER_NAME, configure_telemetry

PROGRAM_NAME = "underwriting-pipeline"
RUN_COMMAND = "run"
EXIT_SUCCESS = 0


def main(argv: list[str] | None = None) -> int:
    """Parse the command line and run the chosen command.

    Args:
        argv: the arguments after the program name; None reads them from sys.argv.

    Returns:
        The process exit code, 0 on success.

    Raises:
        Whatever the run raises; there's no failure handling yet.
    """
    parser = _build_argument_parser()
    arguments = parser.parse_args(argv)
    return run_one_case(arguments.case_id)


def run_one_case(case_id: str) -> int:
    """Run one case through the graph, save its files and print its trace table.

    Args:
        case_id: the submission to run, e.g. "MI-003" for data/submissions/MI-003.txt.

    Returns:
        EXIT_SUCCESS.

    Side effects:
        Calls the LLM (billed); writes <cases_dir>/<case_id>.json, <traces_dir>/<case_id>.jsonl
        and <traces_dir>/otel.jsonl; sends the run to LangSmith if enabled; prints to stdout.
    """
    settings = get_settings()
    tracer_provider = configure_telemetry(settings.otel_traces_file)
    tracer = tracer_provider.get_tracer(TRACER_NAME)
    submission = get_submission_service().get_submission(case_id)
    context = _build_pipeline_context(settings, tracer)

    with langsmith_tracing(settings):
        final_state = run_case(submission, context)

    case_files = write_case_files(
        final_state, cases_dir=settings.cases_dir, traces_dir=settings.traces_dir
    )
    print(f"Case {final_state.case_id}: {final_state.status}")
    print(format_trace_table(final_state.attempts))
    print(f"Case record:   {case_files['case_file']}")
    print(f"Trace records: {case_files['trace_file']}")
    return EXIT_SUCCESS


def _build_argument_parser() -> argparse.ArgumentParser:
    """Describe the commands the CLI accepts; for now only `run <case_id>`.

    Returns:
        A parser whose result has a case_id attribute.
    """
    parser = argparse.ArgumentParser(
        prog=PROGRAM_NAME, description="Mortgage insurance underwriting pipeline."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser(RUN_COMMAND, help="Run one case end to end.")
    run_parser.add_argument("case_id", help="The case to run, e.g. MI-003.")
    return parser


def _build_pipeline_context(settings: Settings, tracer: Tracer) -> PipelineContext:
    """Build the real dependencies the graph's nodes use.

    Args:
        settings: the loaded settings; picks the LLM provider, model and keys.
        tracer: the configured provider's tracer, writing to settings.otel_traces_file.

    Returns:
        A PipelineContext with the configured LLM adapter, the file-backed records
        service, the UTC clock and the tracer.
    """
    return PipelineContext(
        llm=build_llm_adapter(settings),
        borrower_records_service=get_borrower_records_service(),
        get_current_time=_get_utc_now,
        tracer=tracer,
    )


def _get_utc_now() -> datetime:
    """Return the current time in UTC; the run's clock.

    Returns:
        A timezone-aware datetime.
    """
    return datetime.now(UTC)
