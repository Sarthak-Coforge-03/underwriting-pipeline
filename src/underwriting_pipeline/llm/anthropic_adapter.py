"""The Anthropic adapter: the only module that imports the anthropic SDK.

Works with any Anthropic client (first-party or AnthropicFoundry); providers.py
decides which one. Translates every SDK failure into the neutral errors in llm.errors.

Each call is traced to LangSmith as an "llm" step, with the model name and token usage,
whenever LangSmith tracing is on. LangSmith prices steps by its own model table, so it
may show no cost, or a wrong one, for a Foundry deployment name; the pipeline's trace
records remain the source of truth for cost.
"""

from typing import Any

import anthropic
import pydantic
from langsmith import traceable
from pydantic import BaseModel

from underwriting_pipeline.llm.errors import (
    InvalidAgentOutput,
    LlmRequestRejected,
    LlmTimeout,
    LlmUnavailable,
)
from underwriting_pipeline.llm.port import LlmAdapter, LlmRequest, LlmResult

# Medium is Opus 5.5's own default; set explicitly so a default change can't move costs.
EFFORT = "medium"
# Room for the structured reply plus internal reasoning, which is billed as output.
MAX_OUTPUT_TOKENS = 16000
# One attempt's limit; the pipeline owns retries, so the SDK's are turned off.
TIMEOUT_SECONDS = 60
SDK_MAX_RETRIES = 0
FIRST_SERVER_ERROR_STATUS = 500
# How each call appears in LangSmith: the step's name, and the provider it reports.
LLM_RUN_NAME = "claude"
LANGSMITH_PROVIDER = "anthropic"


def _describe_call_inputs(inputs: dict[str, Any]) -> dict[str, object]:
    """What LangSmith shows as a call's input: the prompts as a chat, and the stage.

    Args:
        inputs: the traced method's arguments, {"self": the adapter, "request": LlmRequest}.

    Returns:
        {"messages": [system message, user message], "stage": e.g. "intake"}; leaves out
        the adapter and the output model class, which aren't readable as data.
    """
    request = inputs["request"]
    return {
        "messages": [
            {"role": "system", "content": request.system_prompt},
            {"role": "user", "content": request.user_content},
        ],
        "stage": request.stage,
    }


def _describe_call_outputs(result: LlmResult) -> dict[str, object]:
    """What LangSmith shows as a call's output: the parsed reply and its token usage.

    Args:
        result: the call's LlmResult.

    Returns:
        {"output": the parsed reply as JSON, "usage_metadata": {"input_tokens",
        "output_tokens", "total_tokens"}}; usage_metadata is the key LangSmith reads tokens from.
    """
    return {
        "output": result.parsed.model_dump(mode="json"),
        "usage_metadata": {
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "total_tokens": result.input_tokens + result.output_tokens,
        },
    }


class AnthropicAdapter(LlmAdapter):
    """Sends structured-output requests through an Anthropic client.

    Attributes:
        client: the SDK client, e.g. AnthropicFoundry(..., max_retries=0).
        model_id: the model or Foundry deployment name, e.g. "claude-opus-5-5-fast".
    """

    def __init__(self, client: anthropic.Anthropic, model_id: str) -> None:
        """Set the client and the model to call.

        Args:
            client: an Anthropic client built with max_retries=0 and a timeout.
            model_id: the model ID, or on Foundry the deployment name.
        """
        self.client = client
        self.model_id = model_id

    def generate_structured[OutputT: BaseModel](
        self, request: LlmRequest[OutputT]
    ) -> LlmResult[OutputT]:
        """Send the request and return the reply parsed into request.output_model.

        Args:
            request: the prompts, the stage name and the output model.

        Returns:
            LlmResult with the parsed reply, the deployment called and the billed token counts.

        Raises:
            LlmTimeout: the call took longer than TIMEOUT_SECONDS.
            LlmUnavailable: connection error, rate limit (429) or server error (5xx).
            LlmRequestRejected: any other HTTP error, e.g. 400 or 401.
            InvalidAgentOutput: refused, cut off at MAX_OUTPUT_TOKENS, or unparseable.
        """
        # The model name differs per adapter, so it's passed per call, not in the decorator.
        return self._generate_traced(
            request,
            langsmith_extra={
                "metadata": {
                    "ls_provider": LANGSMITH_PROVIDER,
                    "ls_model_name": self.model_id,
                }
            },
        )

    @traceable(
        run_type="llm",
        name=LLM_RUN_NAME,
        process_inputs=_describe_call_inputs,
        process_outputs=_describe_call_outputs,
    )
    def _generate_traced[OutputT: BaseModel](
        self, request: LlmRequest[OutputT]
    ) -> LlmResult[OutputT]:
        """Make the call as one LangSmith "llm" step; a raised error marks the step failed.

        Args:
            request: the prompts, the stage name and the output model.

        Returns:
            See generate_structured.

        Raises:
            See generate_structured.
        """
        response = self._send(request)
        _check_stop_reason(response, request.stage)
        if response.parsed_output is None:
            raise InvalidAgentOutput(request.stage, "the reply had no parsed output")
        return LlmResult[OutputT](
            parsed=response.parsed_output,
            # The deployment we called, not response.model: Foundry bills per deployment,
            # and the response may name only the base model (fast and standard alike).
            model=self.model_id,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )

    def _send[OutputT: BaseModel](
        self, request: LlmRequest[OutputT]
    ) -> anthropic.types.ParsedMessage[OutputT]:
        """Call messages.parse, translating SDK exceptions into neutral LLM errors.

        Args:
            request: the prompts, the stage name and the output model.

        Returns:
            The SDK's parsed message, not yet checked.

        Raises:
            LlmTimeout, LlmUnavailable, LlmRequestRejected, InvalidAgentOutput: see generate_structured.
        """
        stage = request.stage
        # Most specific first: APITimeoutError is an APIConnectionError, and
        # RateLimitError is an APIStatusError.
        try:
            return self.client.messages.parse(
                model=self.model_id,
                max_tokens=MAX_OUTPUT_TOKENS,
                system=request.system_prompt,
                messages=[{"role": "user", "content": request.user_content}],
                output_config={"effort": EFFORT},
                output_format=request.output_model,
            )
        except anthropic.APITimeoutError as error:
            raise LlmTimeout(stage, f"timed out after {TIMEOUT_SECONDS}s") from error
        except anthropic.RateLimitError as error:
            raise LlmUnavailable(stage, "rate limited (HTTP 429)") from error
        except anthropic.APIStatusError as error:
            raise _translate_status_error(error, stage) from error
        except anthropic.APIConnectionError as error:
            raise LlmUnavailable(stage, "could not connect") from error
        except pydantic.ValidationError as error:
            raise InvalidAgentOutput(
                stage, "the reply did not match the schema"
            ) from error


def _translate_status_error(error: anthropic.APIStatusError, stage: str) -> Exception:
    """Map an HTTP error to LlmUnavailable (5xx, worth retrying) or LlmRequestRejected.

    Args:
        error: the SDK's HTTP status error.
        stage: the pipeline stage that made the call.

    Returns:
        The neutral error to raise; not raised here.
    """
    reason = f"HTTP {error.status_code}: {error.message}"
    if error.status_code >= FIRST_SERVER_ERROR_STATUS:
        return LlmUnavailable(stage, reason)
    return LlmRequestRejected(stage, reason)


def _check_stop_reason(response: anthropic.types.ParsedMessage, stage: str) -> None:
    """Refuse a reply that was declined or cut off, before anything reads its content.

    Args:
        response: the SDK's parsed message.
        stage: the pipeline stage that made the call.

    Raises:
        InvalidAgentOutput: if stop_reason is "refusal" or "max_tokens".
    """
    if response.stop_reason == "refusal":
        category = None
        if response.stop_details is not None:
            category = response.stop_details.category
        raise InvalidAgentOutput(stage, f"the model refused (category: {category})")
    if response.stop_reason == "max_tokens":
        raise InvalidAgentOutput(
            stage, f"the reply was cut off at {MAX_OUTPUT_TOKENS} tokens"
        )
