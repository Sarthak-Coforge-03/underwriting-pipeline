"""Settings loaded once from environment variables and the .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import DirectoryPath, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Every value needs a builder in llm/factory.py; a test checks they stay in step.
LlmProvider = Literal["anthropic_foundry"]

# Relative to the repo root, where every command is run from.
DEFAULT_CREDIT_REPORTS_DIR = Path("data/mock/credit_reports")
DEFAULT_EMPLOYMENT_DIR = Path("data/mock/employment")
DEFAULT_VALUATIONS_DIR = Path("data/mock/valuations")
DEFAULT_SUBMISSIONS_DIR = Path("data/submissions")
DEFAULT_LLM_PROVIDER: LlmProvider = "anthropic_foundry"
# Fast mode on Foundry is its own deployment, billed at $8 / $40 per 1M tokens.
DEFAULT_LLM_MODEL = "claude-opus-5-5-fast"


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
        llm_provider: which builder in llm/factory.py makes the adapter.
        llm_model: the model ID, or on Foundry the deployment name.
        anthropic_foundry_base_url: the Foundry endpoint, e.g.
            "https://<resource>.services.ai.azure.com/anthropic"; None until configured.
        anthropic_foundry_api_key: the Foundry API key; SecretStr so it never prints.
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
    llm_provider: LlmProvider = DEFAULT_LLM_PROVIDER
    llm_model: str = DEFAULT_LLM_MODEL
    anthropic_foundry_base_url: str | None = None
    anthropic_foundry_api_key: SecretStr | None = None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings, loading them on the first call.

    Returns:
        The same Settings instance on every call.

    Raises:
        pydantic.ValidationError: if a configured folder doesn't exist.
    """
    return Settings()
