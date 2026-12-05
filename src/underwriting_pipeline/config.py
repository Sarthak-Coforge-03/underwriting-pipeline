"""Settings loaded once from environment variables and the .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import DirectoryPath, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from underwriting_pipeline.llm.fault_injection import parse_fault_spec
from underwriting_pipeline.llm.pricing import UnknownModelPrice, get_model_price

# Every value needs a builder in llm/factory.py; a test checks they stay in step.
LlmProvider = Literal["anthropic_foundry"]

# Relative to the repo root, where every command is run from.
DEFAULT_CREDIT_REPORTS_DIR = Path("data/mock/credit_reports")
DEFAULT_EMPLOYMENT_DIR = Path("data/mock/employment")
DEFAULT_VALUATIONS_DIR = Path("data/mock/valuations")
DEFAULT_SUBMISSIONS_DIR = Path("data/submissions")
DEFAULT_CASES_DIR = Path("cases")
DEFAULT_TRACES_DIR = Path("traces")
OTEL_TRACES_FILE_NAME = "otel.jsonl"
DEFAULT_LLM_PROVIDER: LlmProvider = "anthropic_foundry"
# Fast mode on Foundry is its own deployment, billed at $8 / $40 per 1M tokens.
DEFAULT_LLM_MODEL = "claude-opus-5-5-fast"
DEFAULT_LANGSMITH_PROJECT = "mi-underwriting"


class Settings(BaseSettings):
    """Where the pipeline reads its input data from, and how it reaches Claude.

    Each field is read from the environment variable of the same name in upper
    case (e.g. CREDIT_REPORTS_DIR), then from .env, then falls back to its default.
    The ANTHROPIC_* names match the anthropic SDK's own variables.

    Attributes:
        credit_reports_dir: folder of credit reports, one <borrower_id>.json each.
        employment_dir: folder of employment records, one <borrower_id>.json each.
        valuations_dir: folder of property valuations, one <borrower_id>.json each.
        submissions_dir: folder of underwriter reports, one <case_id>.txt each.
        cases_dir: where finished case records go, one <case_id>.json each.
        traces_dir: where trace records go, one <case_id>.jsonl each, plus otel.jsonl.
        llm_provider: which builder in llm/factory.py makes the adapter.
        llm_model: the model ID, or on Foundry the deployment name.
        anthropic_foundry_base_url: the Foundry endpoint, e.g.
            "https://<resource>.services.ai.azure.com/anthropic"; None until configured.
        anthropic_foundry_api_key: the Foundry API key; SecretStr so it never prints.
        langsmith_tracing: whether graph runs are sent to LangSmith; off by default.
        langsmith_api_key: the LangSmith API key; required when tracing is on.
        langsmith_project: the LangSmith project runs go to, e.g. "mi-underwriting".
        fault: a simulated LLM failure for demos, e.g. "risk_scoring:timeout", which
            fails every call from that stage in every case; None (the default) for none.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        # One shared instance for the whole process, so nothing may change it.
        frozen=True,
        # Keys for later settings (API keys, LangSmith) may already be in .env.
        extra="ignore",
        # Check the default folders exist too, not only overridden ones.
        validate_default=True,
    )

    credit_reports_dir: DirectoryPath = DEFAULT_CREDIT_REPORTS_DIR
    employment_dir: DirectoryPath = DEFAULT_EMPLOYMENT_DIR
    valuations_dir: DirectoryPath = DEFAULT_VALUATIONS_DIR
    submissions_dir: DirectoryPath = DEFAULT_SUBMISSIONS_DIR
    # Output folders: plain Path, because the run creates them on first write.
    cases_dir: Path = DEFAULT_CASES_DIR
    traces_dir: Path = DEFAULT_TRACES_DIR
    llm_provider: LlmProvider = DEFAULT_LLM_PROVIDER
    llm_model: str = DEFAULT_LLM_MODEL
    anthropic_foundry_base_url: str | None = None
    anthropic_foundry_api_key: SecretStr | None = None
    langsmith_tracing: bool = False
    langsmith_api_key: SecretStr | None = None
    langsmith_project: str = DEFAULT_LANGSMITH_PROJECT
    fault: str | None = None

    @property
    def otel_traces_file(self) -> Path:
        """The OpenTelemetry span file, kept beside the trace records so TRACES_DIR moves both.

        Returns:
            traces_dir / "otel.jsonl", e.g. Path("traces/otel.jsonl").
        """
        return self.traces_dir / OTEL_TRACES_FILE_NAME

    @model_validator(mode="after")
    def _require_langsmith_key_when_tracing(self) -> "Settings":
        """Refuse LangSmith tracing without a key, so a run never fails halfway to send.

        Returns:
            These settings, unchanged.

        Raises:
            ValueError: if langsmith_tracing is on and langsmith_api_key is unset;
                pydantic reports it as a ValidationError.
        """
        if self.langsmith_tracing and self.langsmith_api_key is None:
            raise ValueError("LANGSMITH_TRACING is on but LANGSMITH_API_KEY is not set")
        return self

    @field_validator("llm_model")
    @classmethod
    def _require_priced_model(cls, llm_model: str) -> str:
        """Refuse a model with no price, so no run ever traces an unknown cost.

        Args:
            llm_model: the configured model or deployment name.

        Returns:
            llm_model, unchanged.

        Raises:
            ValueError: if PRICE_BY_MODEL has no entry for it; pydantic reports it
                as a ValidationError naming LLM_MODEL.
        """
        try:
            get_model_price(llm_model)
        except UnknownModelPrice as error:
            # Only ValueError becomes a ValidationError; a LookupError would escape raw.
            raise ValueError(str(error)) from error
        return llm_model

    @field_validator("fault")
    @classmethod
    def _require_valid_fault(cls, fault: str | None) -> str | None:
        """Refuse a malformed FAULT at startup, so a demo never runs without its fault.

        Args:
            fault: the configured FAULT value, or None.

        Returns:
            fault, unchanged.

        Raises:
            ValueError: from parse_fault_spec; pydantic reports it as a ValidationError
                naming FAULT.
        """
        if fault is not None:
            parse_fault_spec(fault)
        return fault


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings, loading them on the first call.

    Returns:
        The same Settings instance on every call.

    Raises:
        pydantic.ValidationError: if a configured folder doesn't exist, or LLM_MODEL
            has no price.
    """
    return Settings()
