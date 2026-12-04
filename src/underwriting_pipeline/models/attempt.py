"""The trace record: one per agent step, appended to the case as it runs."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, JsonValue


class AttemptRecord(BaseModel):
    """What one agent step did: its input and output, how long it took, and its tokens and cost.

    Attributes:
        case_id: the case, e.g. "MI-003".
        stage: the agent, e.g. "intake".
        started_at: when the step started (UTC).
        duration_ms: how long it took, in whole milliseconds.
        agent_input: what the agent was given, as JSON, e.g. {"report_text": "..."}.
        agent_output: the agent's result, as JSON.
        model: the model or deployment called, e.g. "claude-opus-5-5-fast".
        input_tokens: tokens sent, as billed.
        output_tokens: tokens generated, as billed.
        cost_usd: what those tokens cost at the model's rates.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    stage: str
    started_at: datetime
    duration_ms: int
    agent_input: dict[str, JsonValue]
    agent_output: dict[str, JsonValue]
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
