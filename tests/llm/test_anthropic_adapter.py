from types import SimpleNamespace

import anthropic
import httpx2
import pydantic
import pytest
from langsmith import Client, trace, tracing_context
from pydantic import BaseModel

from underwriting_pipeline.llm.anthropic_adapter import AnthropicAdapter
from underwriting_pipeline.llm.errors import (
    InvalidAgentOutput,
    LlmRequestRejected,
    LlmTimeout,
    LlmUnavailable,
)
from underwriting_pipeline.llm.port import LlmRequest, LlmResult

DEPLOYMENT_NAME = "claude-opus-5-5-fast"
BASE_MODEL_NAME = "claude-opus-5-5"
SDK_REQUEST_URL = "https://example.invalid/v1/messages"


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


def _build_status_error(
    error_class: type[anthropic.APIStatusError], status_code: int
) -> anthropic.APIStatusError:
    """Build an SDK HTTP error as the client raises it for a given status code.

    Args:
        error_class: the SDK class for that status, e.g. anthropic.RateLimitError.
        status_code: the HTTP status, e.g. 429.

    Returns:
        The SDK error, carrying a response with that status.
    """
    sdk_request = httpx2.Request("POST", SDK_REQUEST_URL)
    sdk_response = httpx2.Response(status_code, request=sdk_request)
    return error_class(f"HTTP {status_code}", response=sdk_response, body=None)


def _build_connection_error() -> anthropic.APIConnectionError:
    """Build the SDK error raised when the endpoint can't be reached.

    Returns:
        An APIConnectionError for a request to SDK_REQUEST_URL.
    """
    sdk_request = httpx2.Request("POST", SDK_REQUEST_URL)
    return anthropic.APIConnectionError(request=sdk_request)


def _build_schema_mismatch_error() -> pydantic.ValidationError:
    """Produce a real pydantic error, as the SDK raises when a reply doesn't fit the schema.

    Returns:
        The ValidationError from validating an empty dict as CapitalAnswer.

    Raises:
        AssertionError: if the empty dict unexpectedly validates.
    """
    try:
        CapitalAnswer.model_validate({})
    except pydantic.ValidationError as validation_error:
        return validation_error
    raise AssertionError("an empty dict should not validate as CapitalAnswer")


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


def test_anthropic_adapter_traces_call_as_llm_run_with_model_and_tokens() -> None:
    """With LangSmith tracing on, the call is one "llm" step naming the deployment and its 120 / 45 tokens."""
    response = _build_response("end_turn", CapitalAnswer(capital="Paris"))
    adapter = _build_adapter(StubMessages(response=response))
    # "local" records the run tree in memory and sends nothing; the client is never used.
    with (
        tracing_context(enabled="local", client=Client(api_key="unused")),
        trace("case") as parent_run,
    ):
        adapter.generate_structured(_build_request())

    llm_runs = []
    for child_run in parent_run.child_runs:
        llm_runs.append(
            {
                "run_type": child_run.run_type,
                "model_name": child_run.metadata["ls_model_name"],
                "usage_metadata": child_run.outputs["usage_metadata"],
            }
        )
    assert llm_runs == [
        {
            "run_type": "llm",
            "model_name": DEPLOYMENT_NAME,
            "usage_metadata": {
                "input_tokens": 120,
                "output_tokens": 45,
                "total_tokens": 165,
            },
        }
    ]


def test_anthropic_adapter_refusal_raises_invalid_agent_output() -> None:
    """A refusal stop reason is never read as an answer: it raises InvalidAgentOutput."""
    response = _build_response("refusal", None)
    adapter = _build_adapter(StubMessages(response=response))

    with pytest.raises(InvalidAgentOutput):
        adapter.generate_structured(_build_request())


def test_anthropic_adapter_sdk_timeout_raises_llm_timeout() -> None:
    """The SDK's APITimeoutError is translated into the neutral, retryable LlmTimeout."""
    sdk_request = httpx2.Request("POST", SDK_REQUEST_URL)
    timeout_error = anthropic.APITimeoutError(request=sdk_request)
    adapter = _build_adapter(StubMessages(error=timeout_error))

    with pytest.raises(LlmTimeout):
        adapter.generate_structured(_build_request())


@pytest.mark.parametrize(
    ("sdk_error", "expected_error_class"),
    [
        pytest.param(
            _build_status_error(anthropic.RateLimitError, 429),
            LlmUnavailable,
            id="rate_limit_429",
        ),
        pytest.param(
            _build_status_error(anthropic.InternalServerError, 500),
            LlmUnavailable,
            id="server_error_500",
        ),
        pytest.param(
            _build_status_error(anthropic.BadRequestError, 400),
            LlmRequestRejected,
            id="bad_request_400",
        ),
        pytest.param(_build_connection_error(), LlmUnavailable, id="connection_error"),
        pytest.param(
            _build_schema_mismatch_error(), InvalidAgentOutput, id="schema_mismatch"
        ),
    ],
)
def test_anthropic_adapter_sdk_error_maps_to_neutral_error(
    sdk_error: Exception, expected_error_class: type[Exception]
) -> None:
    """Each SDK failure becomes our neutral error: 429/5xx/connection retryable, 400 and bad schema not."""
    adapter = _build_adapter(StubMessages(error=sdk_error))

    with pytest.raises(expected_error_class):
        adapter.generate_structured(_build_request())


@pytest.mark.parametrize(
    ("stop_reason", "parsed_output"),
    [
        pytest.param("max_tokens", CapitalAnswer(capital="Par"), id="cut_off"),
        pytest.param("end_turn", None, id="no_parsed_output"),
    ],
)
def test_anthropic_adapter_unusable_reply_raises_invalid_agent_output(
    stop_reason: str, parsed_output: CapitalAnswer | None
) -> None:
    """A reply cut off at max_tokens, or one with no parsed output, is never used as an answer."""
    response = _build_response(stop_reason, parsed_output)
    adapter = _build_adapter(StubMessages(response=response))

    with pytest.raises(InvalidAgentOutput):
        adapter.generate_structured(_build_request())
