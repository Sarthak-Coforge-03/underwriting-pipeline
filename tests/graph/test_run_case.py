import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from opentelemetry.trace import NoOpTracer, Tracer

from tests.fakes import RecordingSleep, ScriptedLlmAdapter, TickingClock
from tests.samples import (
    REPORT_TEXT_MI003,
    build_b1003_records_service,
    build_mi003_details,
    build_mi003_extraction,
)
from underwriting_pipeline.graph.build import run_case
from underwriting_pipeline.graph.context import PipelineContext
from underwriting_pipeline.models.applicant import IntakeExtraction
from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.models.decision import Outcome, RecommendationFindings
from underwriting_pipeline.models.enrichment import EnrichmentFindings
from underwriting_pipeline.models.risk import RiskSignalFindings
from underwriting_pipeline.submissions.models import Submission
from underwriting_pipeline.telemetry.otel import TRACER_NAME, build_tracer_provider

RUN_STARTED_AT = datetime(2026, 11, 20, 9, 0, 0, tzinfo=UTC)
CLOCK_STEP = timedelta(seconds=1)


def _run_mi003_case(tracer: Tracer, outcome: Outcome = "refer") -> CaseState:
    """Run MI-003 through the graph with scripted LLM replies and B-1003's in-memory records.

    Args:
        tracer: where the run's spans go; NoOpTracer() when a test doesn't read them.
        outcome: the outcome the scripted recommendation proposes; default "refer".

    Returns:
        The final CaseState.
    """
    llm = ScriptedLlmAdapter(
        {
            IntakeExtraction: build_mi003_extraction(build_mi003_details()),
            EnrichmentFindings: EnrichmentFindings(discrepancies=[], new_data=[]),
            RiskSignalFindings: RiskSignalFindings(signals=[]),
            RecommendationFindings: RecommendationFindings(
                outcome=outcome,
                reasons=["Credit score 684 is in the refer zone (620–699)"],
            ),
        }
    )
    context = PipelineContext(
        llm=llm,
        borrower_records_service=build_b1003_records_service(),
        get_current_time=TickingClock(RUN_STARTED_AT, CLOCK_STEP),
        tracer=tracer,
        sleep=RecordingSleep(),
    )
    submission = Submission(case_id="MI-003", report_text=REPORT_TEXT_MI003)
    return run_case(submission, context)


def _read_span_names_with_parent_names(traces_file: Path) -> list[dict[str, object]]:
    """Read the spans a run wrote and pair each span's name with its parent span's name.

    Args:
        traces_file: a JSON-lines file written by the span exporter.

    Returns:
        One {"name": ..., "parent": parent's name or None} dict per span, in file order.
    """
    written_spans = []
    for line in traces_file.read_text(encoding="utf-8").splitlines():
        written_spans.append(json.loads(line))

    span_name_by_id = {}
    for written_span in written_spans:
        span_name_by_id[written_span["context"]["span_id"]] = written_span["name"]

    names_with_parent_names = []
    for written_span in written_spans:
        parent_name = span_name_by_id.get(written_span["parent_id"])
        names_with_parent_names.append(
            {"name": written_span["name"], "parent": parent_name}
        )
    return names_with_parent_names


def test_run_case_mi003_completes_with_each_step_handing_on_through_state() -> None:
    """MI-003 completes: records (92,000), moderate risk, Claude's refer stands; 3 approve blockers kept."""
    final_state = _run_mi003_case(NoOpTracer())

    assert {
        "status": final_state.status,
        "borrower_id": final_state.applicant.details.borrower_id.value,
        "verified_income": final_state.enrichment.verified.annual_income,
        "risk_tier": final_state.risk.scorecard.tier,
        "outcome": final_state.decision.outcome,
        "decided_by": final_state.decision.decided_by,
        "blocker_count": len(final_state.approve_blockers),
        "is_finished": final_state.finished_at is not None,
    } == {
        "status": "completed",
        "borrower_id": "B-1003",
        "verified_income": 92000,
        "risk_tier": "moderate",
        "outcome": "refer",
        "decided_by": "llm",
        "blocker_count": 3,
        "is_finished": True,
    }


def test_run_case_mi003_blocked_approve_ends_as_code_override_refer() -> None:
    """A scripted approve for MI-003 (credit and DTI refer, gift letter pending) is overridden to refer."""
    final_state = _run_mi003_case(NoOpTracer(), outcome="approve")

    decision = final_state.decision
    assert {
        "outcome": decision.outcome,
        "decided_by": decision.decided_by,
        "premium_tier": decision.premium_tier,
    } == {"outcome": "refer", "decided_by": "code_override", "premium_tier": None}


def test_run_case_mi003_records_one_attempt_per_agent_in_order() -> None:
    """The trace holds one record per agent, in pipeline order; fetch_records adds none."""
    final_state = _run_mi003_case(NoOpTracer())

    attempt_stages = [attempt.stage for attempt in final_state.attempts]
    assert attempt_stages == ["intake", "enrichment", "risk_scoring", "recommendation"]


def test_run_case_mi003_traces_each_agent_stage_under_one_case_span(
    tmp_path: Path,
) -> None:
    """Each agent stage's span is a child of the case span; the case span has no parent."""
    traces_file = tmp_path / "otel.jsonl"
    tracer = build_tracer_provider(traces_file).get_tracer(TRACER_NAME)

    _run_mi003_case(tracer)

    assert _read_span_names_with_parent_names(traces_file) == [
        {"name": "pipeline.stage.intake", "parent": "pipeline.case"},
        {"name": "pipeline.stage.enrichment", "parent": "pipeline.case"},
        {"name": "pipeline.stage.risk_scoring", "parent": "pipeline.case"},
        {"name": "pipeline.stage.recommendation", "parent": "pipeline.case"},
        {"name": "pipeline.stage.decision_check", "parent": "pipeline.case"},
        {"name": "pipeline.case", "parent": None},
    ]
