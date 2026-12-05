"""risk_scoring_agent: Claude labels the open items with risk signals; code does every number."""

import json
from pathlib import Path

from underwriting_pipeline.agents.open_items import collect_open_items, list_flags
from underwriting_pipeline.checks.citations import find_citation_problems
from underwriting_pipeline.llm.errors import InvalidAgentOutput
from underwriting_pipeline.llm.port import LlmAdapter, LlmRequest
from underwriting_pipeline.models.agent_result import AgentResult
from underwriting_pipeline.models.applicant import Applicant, IntakeFlags
from underwriting_pipeline.models.enrichment import Enrichment
from underwriting_pipeline.models.risk import Risk, RiskSignalFindings
from underwriting_pipeline.rules.metrics import compute_risk_metrics
from underwriting_pipeline.rules.risk_zones import place_risk_zones
from underwriting_pipeline.rules.scorecard import score_risk

STAGE = "risk_scoring"
PROMPT_FILE = Path(__file__).parent / "prompts" / "risk_scoring.md"
SYSTEM_PROMPT = PROMPT_FILE.read_text(encoding="utf-8")
JSON_INDENT = 2


def risk_scoring_agent(
    applicant: Applicant,
    enrichment: Enrichment,
    llm: LlmAdapter,
) -> AgentResult[Risk]:
    """Compute the metrics and zones, have Claude pick cited signals, then score the case.

    Args:
        applicant: intake's result; gives the loan terms and the flags F1….
        enrichment: enrichment's result; gives the verified figures and D1…, N1….
        llm: the adapter to call, real (Foundry) or a test fake.

    Returns:
        AgentResult whose output is the Risk (metrics, zones, signals, scorecard), plus
        the call's model and token counts.

    Raises:
        MissingRiskInput: if the loan amount, purchase price or housing payment is null.
        InvalidAgentOutput: if a signal cites no items or an item that doesn't exist.
        LlmTimeout, LlmUnavailable, LlmRequestRejected: passed through from the adapter.
    """
    # Computed before the call, so a case missing loan terms fails without paying for one.
    metrics = compute_risk_metrics(applicant.details, enrichment.verified)
    request = _build_request(applicant.flags, enrichment)
    llm_result = llm.generate_structured(request)
    findings = llm_result.parsed
    _raise_if_citation_problems(findings, applicant.flags, enrichment)
    zones = place_risk_zones(metrics)
    signal_types = [signal.signal_type for signal in findings.signals]
    risk = Risk(
        metrics=metrics,
        zones=zones,
        signals=findings.signals,
        scorecard=score_risk(zones, signal_types),
    )
    return AgentResult[Risk](
        output=risk,
        model=llm_result.model,
        input_tokens=llm_result.input_tokens,
        output_tokens=llm_result.output_tokens,
    )


def _build_request(
    flags: IntakeFlags, enrichment: Enrichment
) -> LlmRequest[RiskSignalFindings]:
    """Put only the open items in a tag; no metrics or zones, so Claude labels, not scores.

    Args:
        flags: intake's flags, numbered F1….
        enrichment: enrichment's result; its discrepancies and new data are sent.

    Returns:
        A request for RiskSignalFindings with the risk scoring system prompt.
    """
    open_items = collect_open_items(flags, enrichment)
    open_items_json = json.dumps(open_items, indent=JSON_INDENT)
    return LlmRequest[RiskSignalFindings](
        stage=STAGE,
        system_prompt=SYSTEM_PROMPT,
        user_content=f"<open_items>\n{open_items_json}\n</open_items>",
        output_model=RiskSignalFindings,
    )


def _raise_if_citation_problems(
    findings: RiskSignalFindings, flags: IntakeFlags, enrichment: Enrichment
) -> None:
    """Fail the attempt if a signal cites no items, or an item the case doesn't have.

    Args:
        findings: Claude's reply.
        flags: intake's flags, F1….
        enrichment: enrichment's result, D1… and N1….

    Raises:
        InvalidAgentOutput: listing every citation problem.
    """
    known_item_ids = set()
    for flag in list_flags(flags):
        known_item_ids.add(flag.item_id)
    for discrepancy in enrichment.discrepancies:
        known_item_ids.add(discrepancy.item_id)
    for new_data_item in enrichment.new_data:
        known_item_ids.add(new_data_item.item_id)
    problems = find_citation_problems(findings.signals, known_item_ids)
    if problems:
        raise InvalidAgentOutput(STAGE, "; ".join(problems))
