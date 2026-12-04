"""What every agent returns: its checked output plus the usage of the LLM call behind it."""

from pydantic import BaseModel, ConfigDict


class AgentResult[OutputT: BaseModel](BaseModel):
    """An agent's output together with the call's model and tokens, so nodes can trace it.

    Attributes:
        output: the agent's checked result, e.g. an Applicant or an Enrichment.
        model: the model that served the call, e.g. "claude-opus-5-5".
        input_tokens: tokens sent, as billed.
        output_tokens: tokens generated, as billed (includes internal reasoning).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    output: OutputT
    model: str
    input_tokens: int
    output_tokens: int
