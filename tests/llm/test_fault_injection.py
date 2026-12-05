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
RISK_SCORING_TIMEOUT = FaultSpec(stage="risk_scoring", fault_kind="timeout")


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


def test_parse_fault_spec_stage_and_kind() -> None:
    """risk_scoring:timeout parses into a FaultSpec with just that stage and kind."""
    fault_spec = parse_fault_spec("risk_scoring:timeout")

    assert fault_spec.model_dump() == {"stage": "risk_scoring", "fault_kind": "timeout"}


@pytest.mark.parametrize(
    "fault_text",
    [
        pytest.param("risk_scoring", id="too_few_parts"),
        pytest.param("risk_scoring:timeout:always", id="old_format_too_many_parts"),
        pytest.param("risk_scoring:explode", id="unknown_kind"),
        pytest.param("risk_scorng:timeout", id="unknown_stage"),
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
