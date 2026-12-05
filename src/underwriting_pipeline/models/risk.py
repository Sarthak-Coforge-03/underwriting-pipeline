"""What risk scoring works with: the numbers code computes before any LLM call."""

from pydantic import BaseModel, ConfigDict


class RiskMetrics(BaseModel):
    """The four factor values the lab-rule zones are placed from, all computed by code.

    Attributes:
        credit_score: the bureau's verified score.
        dti_percent: (housing payment + verified monthly debts) ÷ verified monthly
            income, as a percent rounded to 1 decimal place, e.g. 47.0.
        ltv_percent: loan ÷ the lower of price and estimated value, as a percent
            rounded to 1 decimal place, e.g. 94.0.
        years_since_bankruptcy: whole years since the most recent bankruptcy or
            foreclosure; None if there is none.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    credit_score: int
    dti_percent: float
    ltv_percent: float
    years_since_bankruptcy: int | None
