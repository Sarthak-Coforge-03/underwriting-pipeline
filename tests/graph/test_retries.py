import pytest

from tests.fakes import RecordingSleep
from underwriting_pipeline.data_access.errors import RecordNotFound
from underwriting_pipeline.graph.retries import (
    STEP_ERRORS,
    build_retrying,
    is_retryable,
)
from underwriting_pipeline.llm.errors import (
    InvalidAgentOutput,
    LlmRequestRejected,
    LlmTimeout,
    LlmUnavailable,
)
from underwriting_pipeline.rules.errors import MissingRiskInput

SUCCESS_VALUE = "done"


class ScriptedOperation:
    """An operation that raises the given errors in turn, then succeeds.

    Attributes:
        errors_to_raise: the errors still to raise, first one next.
        calls: how many times it has been called.
    """

    def __init__(self, errors_to_raise: list[Exception]) -> None:
        """Set the errors to raise before succeeding.

        Args:
            errors_to_raise: one error per failing call, e.g. [LlmTimeout(...)] * 2.
        """
        self.errors_to_raise = errors_to_raise
        self.calls = 0

    def __call__(self) -> str:
        """Raise the next scripted error, or return SUCCESS_VALUE once none are left.

        Returns:
            SUCCESS_VALUE.

        Raises:
            The next error in errors_to_raise, if any are left.
        """
        self.calls += 1
        if self.errors_to_raise:
            raise self.errors_to_raise.pop(0)
        return SUCCESS_VALUE


def _run_with_retries(operation: ScriptedOperation) -> dict[str, object]:
    """Run the operation in the same explicit tenacity loop the nodes use.

    Args:
        operation: the scripted operation.

    Returns:
        {"result": SUCCESS_VALUE or None, "error": the final error's class name or
        None, "calls": how many calls were made, "waits": the waits slept between them}.
    """
    sleep = RecordingSleep()
    result = None
    error_name = None
    try:
        for attempt in build_retrying(sleep):
            with attempt:
                result = operation()
    except STEP_ERRORS as error:
        error_name = type(error).__name__
    return {
        "result": result,
        "error": error_name,
        "calls": operation.calls,
        "waits": sleep.waits,
    }


@pytest.mark.parametrize(
    ("error", "expected_retryable"),
    [
        pytest.param(LlmTimeout("risk_scoring", "timed out"), True, id="timeout"),
        pytest.param(LlmUnavailable("intake", "503"), True, id="unavailable"),
        pytest.param(
            InvalidAgentOutput("risk_scoring", "cites D9"), True, id="invalid_output"
        ),
        pytest.param(LlmRequestRejected("intake", "400"), False, id="rejected"),
        pytest.param(
            RecordNotFound("CreditReport", "B-9999"), False, id="record_not_found"
        ),
        pytest.param(MissingRiskInput("loan_amount"), False, id="missing_input"),
    ],
)
def test_is_retryable(error: Exception, expected_retryable: bool) -> None:
    """Only transient LLM failures retry: timeouts, 429/5xx and invalid output."""
    retryable = is_retryable(error)

    assert retryable == expected_retryable


def test_build_retrying_recovers_after_two_timeouts_waiting_1_then_2_seconds() -> None:
    """Two timeouts then success: 3 calls, waits of 1s and 2s, the result returned."""
    operation = ScriptedOperation([LlmTimeout("risk_scoring", "timed out")] * 2)

    outcome = _run_with_retries(operation)

    assert outcome == {"result": "done", "error": None, "calls": 3, "waits": [1, 2]}


def test_build_retrying_stops_after_three_attempts_with_the_real_error() -> None:
    """Always timing out: 3 calls, waits of 1s and 2s, then LlmTimeout itself, not RetryError."""
    operation = ScriptedOperation([LlmTimeout("risk_scoring", "timed out")] * 3)

    outcome = _run_with_retries(operation)

    assert outcome == {
        "result": None,
        "error": "LlmTimeout",
        "calls": 3,
        "waits": [1, 2],
    }


def test_build_retrying_does_not_retry_a_rejected_request() -> None:
    """A 400 rejection fails on the first call with no waits."""
    operation = ScriptedOperation([LlmRequestRejected("intake", "400 bad request")])

    outcome = _run_with_retries(operation)

    assert outcome == {
        "result": None,
        "error": "LlmRequestRejected",
        "calls": 1,
        "waits": [],
    }
