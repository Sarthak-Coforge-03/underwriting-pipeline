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
from underwriting_pipeline.llm.errors import LlmRequestRejected, LlmTimeout
from underwriting_pipeline.models.applicant import IntakeExtraction
from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.models.decision import Outcome, RecommendationFindings
from underwriting_pipeline.models.enrichment import EnrichmentFindings
from underwriting_pipeline.models.risk import RiskSignalFindings
from underwriting_pipeline.submissions.models import Submission
from underwriting_pipeline.telemetry.otel import TRACER_NAME, build_tracer_provider

RUN_STARTED_AT = datetime(2026, 11, 20, 9, 0, 0, tzinfo=UTC)
CLOCK_STEP = timedelta(seconds=1)
NO_SIGNALS = RiskSignalFindings(signals=[])


def _run_mi003_case(
    tracer: Tracer,
    outcome: Outcome = "refer",
    risk_scoring_reply: RiskSignalFindings | Exception = NO_SIGNALS,
    sleep: RecordingSleep | None = None,
) -> CaseState:
    """Run MI-003 through the graph with scripted LLM replies and B-1003's in-memory records.

    Args:
        tracer: where the run's spans go; NoOpTracer() when a test doesn't read them.
        outcome: the outcome the scripted recommendation proposes; default "refer".
        risk_scoring_reply: risk scoring's reply, or an error it raises on every call;
            default no signals.
        sleep: records the waits between retries; a fresh one if not given.

    Returns:
        The final CaseState.
    """
    llm = ScriptedLlmAdapter(
        {
            IntakeExtraction: build_mi003_extraction(build_mi003_details()),
            EnrichmentFindings: EnrichmentFindings(discrepancies=[], new_data=[]),
            RiskSignalFindings: risk_scoring_reply,
            RecommendationFindings: RecommendationFindings(
                outcome=outcome,
                reasons=["Credit score 684 is in the refer zone (620–699)"],
            ),
        }
    )
    if sleep is None:
        sleep = RecordingSleep()
    context = PipelineContext(
        llm=llm,
        borrower_records_service=build_b1003_records_service(),
        get_current_time=TickingClock(RUN_STARTED_AT, CLOCK_STEP),
        tracer=tracer,
        sleep=sleep,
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


def test_run_case_risk_scoring_timeouts_escalate_to_code_refer() -> None:
    """risk_scoring times out 3 times (waits 1s, 2s): escalated, REFER by code, recommendation skipped."""
    sleep = RecordingSleep()

    final_state = _run_mi003_case(
        NoOpTracer(),
        risk_scoring_reply=LlmTimeout("risk_scoring", "timed out after 60s"),
        sleep=sleep,
    )

    assert {
        "status": final_state.status,
        "failed_stage": final_state.failed_stage,
        "decision": final_state.decision.model_dump(),
        "attempt_stages": [attempt.stage for attempt in final_state.attempts],
        "waits": sleep.waits,
    } == {
        "status": "escalated",
        "failed_stage": "risk_scoring",
        "decision": {
            "outcome": "refer",
            "reasons": ["risk_scoring failed after 3 attempts: timeout"],
            "premium_tier": None,
            "decided_by": "code_escalation",
        },
        "attempt_stages": [
            "intake",
            "enrichment",
            "risk_scoring",
            "risk_scoring",
            "risk_scoring",
        ],
        "waits": [1, 2],
    }


def test_run_case_risk_scoring_rejected_escalates_after_one_attempt() -> None:
    """A rejected request isn't retried: 1 risk_scoring attempt, no waits, then escalated."""
    sleep = RecordingSleep()

    final_state = _run_mi003_case(
        NoOpTracer(),
        risk_scoring_reply=LlmRequestRejected("risk_scoring", "400 bad request"),
        sleep=sleep,
    )

    risk_scoring_attempts = []
    for attempt in final_state.attempts:
        if attempt.stage == "risk_scoring":
            risk_scoring_attempts.append(attempt.outcome)
    assert {
        "status": final_state.status,
        "failure_reason": final_state.failure_reason,
        "risk_scoring_outcomes": risk_scoring_attempts,
        "waits": sleep.waits,
    } == {
        "status": "escalated",
        "failure_reason": "risk_scoring failed after 1 attempt: rejected",
        "risk_scoring_outcomes": ["rejected"],
        "waits": [],
    }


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
