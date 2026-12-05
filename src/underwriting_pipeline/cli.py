"""Command line entry point: `run MI-003` runs one case, `run-all` runs every submitted case."""

import argparse
import dataclasses
import time
from datetime import UTC, datetime

from underwriting_pipeline.config import Settings, get_settings
from underwriting_pipeline.graph.build import run_case
from underwriting_pipeline.graph.context import PipelineContext
from underwriting_pipeline.llm.factory import build_llm_adapter
from underwriting_pipeline.llm.fault_injection import (
    FaultInjectingAdapter,
    parse_fault_spec,
)
from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.records.providers import get_borrower_records_service
from underwriting_pipeline.report.case_files import write_case_files
from underwriting_pipeline.report.decision_summary import format_decision
from underwriting_pipeline.report.run_summary import format_run_summary
from underwriting_pipeline.report.trace_table import format_trace_table
from underwriting_pipeline.submissions.providers import get_submission_service
from underwriting_pipeline.telemetry.langsmith import langsmith_tracing
from underwriting_pipeline.telemetry.otel import TRACER_NAME, configure_telemetry

PROGRAM_NAME = "underwriting-pipeline"
RUN_COMMAND = "run"
RUN_ALL_COMMAND = "run-all"
EXIT_SUCCESS = 0


def main(argv: list[str] | None = None) -> int:
    """Parse the command line, set up the pipeline once, and run the chosen command.

    Args:
        argv: the arguments after the program name; None reads them from sys.argv.

    Returns:
        The process exit code, 0 on success; a case that escalates still exits 0.
    """
    parser = _build_argument_parser()
    arguments = parser.parse_args(argv)
    settings = get_settings()
    context = _prepare_pipeline_context(settings)
    with langsmith_tracing(settings):
        if arguments.command == RUN_ALL_COMMAND:
            return run_all_cases(context, settings)
        return run_one_case(arguments.case_id, context, settings)


def run_one_case(case_id: str, context: PipelineContext, settings: Settings) -> int:
    """Run one case, save its files and print its trace table.

    Args:
        case_id: the submission to run, e.g. "MI-003" for data/submissions/MI-003.txt.
        context: the pipeline's dependencies, from _prepare_pipeline_context.
        settings: the loaded settings; gives the output folders.

    Returns:
        EXIT_SUCCESS.
    """
    _run_and_report_case(case_id, context, settings)
    return EXIT_SUCCESS


def run_all_cases(context: PipelineContext, settings: Settings) -> int:
    """Run every submitted case in case ID order, then print the batch summary.

    Args:
        context: the pipeline's dependencies, from _prepare_pipeline_context.
        settings: the loaded settings; gives the output folders.

    Returns:
        EXIT_SUCCESS.
    """
    final_states = []
    for case_id in get_submission_service().list_case_ids():
        final_states.append(_run_and_report_case(case_id, context, settings))
    print("Run summary")
    print(format_run_summary(final_states))
    return EXIT_SUCCESS


def _run_and_report_case(
    case_id: str, context: PipelineContext, settings: Settings
) -> CaseState:
    """Run one case through the graph, write its files and print its trace table.

    Args:
        case_id: the submission to run, e.g. "MI-003".
        context: the pipeline's dependencies.
        settings: the loaded settings; gives the output folders.

    Returns:
        The case's final CaseState.

    Side effects:
        Calls the LLM (billed); writes <cases_dir>/<case_id>.json and
        <traces_dir>/<case_id>.jsonl; prints to stdout.
    """
    submission = get_submission_service().get_submission(case_id)
    case_context = _build_case_context(context, settings.fault, case_id)
    final_state = run_case(submission, case_context)
    case_files = write_case_files(
        final_state, cases_dir=settings.cases_dir, traces_dir=settings.traces_dir
    )
    print(f"Case {final_state.case_id}: {final_state.status}")
    print(format_trace_table(final_state.attempts))
    print(format_decision(final_state))
    print(f"Case record:   {case_files['case_file']}")
    print(f"Trace records: {case_files['trace_file']}")
    print()
    return final_state


def _build_case_context(
    context: PipelineContext, fault: str | None, case_id: str
) -> PipelineContext:
    """The context for one case: the shared one, or a copy whose LLM fails on cue.

    Args:
        context: the run's shared dependencies.
        fault: the FAULT setting, e.g. "risk_scoring:timeout:always@MI-003", or None.
        case_id: the case about to run, e.g. "MI-003".

    Returns:
        context unchanged if no fault targets this case; otherwise a copy whose llm is
        a FaultInjectingAdapter over the real one.

    Side effects:
        Prints "Fault injected: ..." when it injects one, so the output shows it was deliberate.
    """
    if fault is None:
        return context
    fault_spec = parse_fault_spec(fault)
    if not fault_spec.targets_case(case_id):
        return context
    print(
        f"Fault injected: {fault_spec.stage} {fault_spec.fault_kind} "
        f"({fault_spec.frequency})"
    )
    return dataclasses.replace(
        context, llm=FaultInjectingAdapter(context.llm, fault_spec)
    )


def _build_argument_parser() -> argparse.ArgumentParser:
    """Describe the commands the CLI accepts: `run <case_id>` and `run-all`.

    Returns:
        A parser whose result has a command attribute, and case_id for `run`.
    """
    parser = argparse.ArgumentParser(
        prog=PROGRAM_NAME, description="Mortgage insurance underwriting pipeline."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser(RUN_COMMAND, help="Run one case end to end.")
    run_parser.add_argument("case_id", help="The case to run, e.g. MI-003.")
    subparsers.add_parser(
        RUN_ALL_COMMAND,
        help="Run every case in SUBMISSIONS_DIR, then print a cost and latency summary.",
    )
    return parser


def _prepare_pipeline_context(settings: Settings) -> PipelineContext:
    """Start OpenTelemetry and build the real dependencies; call once per process.

    OpenTelemetry lets the global tracer provider be set only once, so run-all
    shares this one context across all its cases.

    Args:
        settings: the loaded settings; picks the LLM, the records folders and the
            span file.

    Returns:
        A PipelineContext with the configured LLM adapter, the file-backed records
        service, the UTC clock, a tracer writing to settings.otel_traces_file, and
        _wait_before_retry for the waits between retries.
    """
    tracer_provider = configure_telemetry(settings.otel_traces_file)
    return PipelineContext(
        llm=build_llm_adapter(settings),
        borrower_records_service=get_borrower_records_service(),
        get_current_time=_get_utc_now,
        tracer=tracer_provider.get_tracer(TRACER_NAME),
        sleep=_wait_before_retry,
    )


def _wait_before_retry(seconds: float) -> None:
    """Say how long the pipeline is backing off, then wait that long.

    Args:
        seconds: the wait tenacity chose, e.g. 1.0, then 2.0.

    Side effects:
        Prints e.g. "Waiting 1s before retrying…", so the backoff shows as it happens.
    """
    # :g drops the ".0" tenacity's float waits carry.
    print(f"Waiting {seconds:g}s before retrying…")
    time.sleep(seconds)


def _get_utc_now() -> datetime:
    """Return the current time in UTC; the run's clock.

    Returns:
        A timezone-aware datetime.
    """
    return datetime.now(UTC)
