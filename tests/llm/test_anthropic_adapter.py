from types import SimpleNamespace

import anthropic
import httpx2
import pytest
from pydantic import BaseModel

from underwriting_pipeline.llm.anthropic_adapter import AnthropicAdapter
from underwriting_pipeline.llm.errors import InvalidAgentOutput, LlmTimeout
from underwriting_pipeline.llm.port import LlmRequest, LlmResult

DEPLOYMENT_NAME = "claude-opus-5-5-fast"
BASE_MODEL_NAME = "claude-opus-5-5"


class CapitalAnswer(BaseModel):
    """A tiny output model standing in for an agent's result."""

    capital: str


class StubMessages:
    """Stands in for client.messages: returns a canned response or raises a canned error."""

    def __init__(self, response: object = None, error: Exception | None = None) -> None:
        """Set what parse() does.

        Args:
            response: what parse() returns when error is None.
            error: an exception parse() raises instead; default None.
        """
        self.response = response
        self.error = error

    def parse(self, **request_arguments: object) -> object:
        """Return the canned response, or raise the canned error.

        Args:
            request_arguments: whatever the adapter sends; ignored.

        Returns:
            The canned response.
        """
        if self.error is not None:
            raise self.error
        return self.response


def _build_adapter(messages: StubMessages) -> AnthropicAdapter:
    """Build an AnthropicAdapter over a stub client with the given messages stub.

    Args:
        messages: the stub standing in for client.messages.

    Returns:
        An adapter that never touches the network.
    """
    stub_client = SimpleNamespace(messages=messages)
    return AnthropicAdapter(stub_client, DEPLOYMENT_NAME)


def _build_request() -> LlmRequest[CapitalAnswer]:
    """Build a request asking for a CapitalAnswer at stage "intake".

    Returns:
        A ready-to-send LlmRequest.
    """
    return LlmRequest[CapitalAnswer](
        stage="intake",
        system_prompt="Answer with the capital city.",
        user_content="France",
        output_model=CapitalAnswer,
    )


def _build_response(stop_reason: str, parsed_output: CapitalAnswer | None) -> object:
    """Build an object shaped like the SDK's ParsedMessage.

    Args:
        stop_reason: e.g. "end_turn" or "refusal".
        parsed_output: the parsed reply, or None.

    Returns:
        An object with stop_reason, stop_details, parsed_output, model and usage.
    """
    return SimpleNamespace(
        stop_reason=stop_reason,
        stop_details=None,
        parsed_output=parsed_output,
        # Foundry may answer with the base model's name; the adapter must not use it.
        model=BASE_MODEL_NAME,
        usage=SimpleNamespace(input_tokens=120, output_tokens=45),
    )


def test_anthropic_adapter_end_turn_returns_parsed_output_and_tokens() -> None:
    """An end_turn reply comes back as LlmResult with the answer, the deployment called and tokens."""
    response = _build_response("end_turn", CapitalAnswer(capital="Paris"))
    adapter = _build_adapter(StubMessages(response=response))

    result = adapter.generate_structured(_build_request())

    assert result == LlmResult[CapitalAnswer](
        parsed=CapitalAnswer(capital="Paris"),
        model=DEPLOYMENT_NAME,
        input_tokens=120,
        output_tokens=45,
    )


def test_anthropic_adapter_refusal_raises_invalid_agent_output() -> None:
    """A refusal stop reason is never read as an answer: it raises InvalidAgentOutput."""
    response = _build_response("refusal", None)
    adapter = _build_adapter(StubMessages(response=response))

    with pytest.raises(InvalidAgentOutput):
        adapter.generate_structured(_build_request())


def test_anthropic_adapter_sdk_timeout_raises_llm_timeout() -> None:
    """The SDK's APITimeoutError is translated into the neutral, retryable LlmTimeout."""
    sdk_request = httpx2.Request("POST", "https://example.invalid/v1/messages")
    timeout_error = anthropic.APITimeoutError(request=sdk_request)
    adapter = _build_adapter(StubMessages(error=timeout_error))

    with pytest.raises(LlmTimeout):
        adapter.generate_structured(_build_request())
