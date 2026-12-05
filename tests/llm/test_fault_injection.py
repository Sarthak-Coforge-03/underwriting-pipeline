import pytest

from tests.fakes import FakeLlmAdapter
from underwriting_pipeline.llm.errors import LlmTimeout
from underwriting_pipeline.llm.fault_injection import (
    FaultInjectingAdapter,
    FaultSpec,
    parse_fault_spec,
)
from underwriting_pipeline.llm.port import LlmRequest
from underwriting_pipeline.models.risk import RiskSignalFindings

NO_SIGNALS = RiskSignalFindings(signals=[])
RISK_SCORING_TIMEOUT = FaultSpec(
    stage="risk_scoring", fault_kind="timeout", frequency="always", case_id="MI-003"
)


def _build_request(stage: str) -> LlmRequest[RiskSignalFindings]:
    """A minimal request from the given stage.

    Args:
        stage: the stage making the call, e.g. "risk_scoring".

    Returns:
        An LlmRequest asking for RiskSignalFindings.
    """
    return LlmRequest[RiskSignalFindings](
        stage=stage,
        system_prompt="system",
        user_content="case",
        output_model=RiskSignalFindings,
    )


@pytest.mark.parametrize(
    ("fault_text", "expected_spec"),
    [
        pytest.param(
            "risk_scoring:timeout:always@MI-003",
            {
                "stage": "risk_scoring",
                "fault_kind": "timeout",
                "frequency": "always",
                "case_id": "MI-003",
            },
            id="one_case",
        ),
        pytest.param(
            "intake:unavailable:always",
            {
                "stage": "intake",
                "fault_kind": "unavailable",
                "frequency": "always",
                "case_id": None,
            },
            id="every_case",
        ),
    ],
)
def test_parse_fault_spec_valid_text(
    fault_text: str, expected_spec: dict[str, object]
) -> None:
    """stage:kind:frequency parses into a FaultSpec; without @case_id it targets every case."""
    fault_spec = parse_fault_spec(fault_text)

    assert fault_spec.model_dump() == expected_spec


@pytest.mark.parametrize(
    "fault_text",
    [
        pytest.param("risk_scoring:timeout", id="too_few_parts"),
        pytest.param("risk_scoring:explode:always", id="unknown_kind"),
        pytest.param("risk_scorng:timeout:always", id="unknown_stage"),
    ],
)
def test_parse_fault_spec_bad_text_raises_value_error(fault_text: str) -> None:
    """A malformed or misspelled FAULT is refused, so a demo never silently injects nothing."""
    with pytest.raises(ValueError):
        parse_fault_spec(fault_text)


def test_fault_injecting_adapter_faulted_stage_raises_simulated_timeout() -> None:
    """A risk_scoring request under a risk_scoring timeout fault raises LlmTimeout."""
    adapter = FaultInjectingAdapter(FakeLlmAdapter(NO_SIGNALS), RISK_SCORING_TIMEOUT)

    with pytest.raises(LlmTimeout):
        adapter.generate_structured(_build_request("risk_scoring"))


def test_fault_injecting_adapter_other_stage_returns_inner_reply() -> None:
    """A recommendation request isn't faulted: the inner adapter's reply comes back."""
    adapter = FaultInjectingAdapter(FakeLlmAdapter(NO_SIGNALS), RISK_SCORING_TIMEOUT)

    result = adapter.generate_structured(_build_request("recommendation"))

    assert result.parsed == NO_SIGNALS
