"""Settings loaded once from environment variables and the .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic import DirectoryPath
from pydantic_settings import BaseSettings, SettingsConfigDict

# Relative to the repo root, where every command is run from.
DEFAULT_CREDIT_REPORTS_DIR = Path("data/mock/credit_reports")
DEFAULT_EMPLOYMENT_DIR = Path("data/mock/employment")
DEFAULT_VALUATIONS_DIR = Path("data/mock/valuations")
DEFAULT_SUBMISSIONS_DIR = Path("data/submissions")


class Settings(BaseSettings):
    """Where the pipeline reads its input data from.

    Each field is read from the environment variable of the same name in upper
    case (e.g. CREDIT_REPORTS_DIR), then from .env, then falls back to its default.

    Attributes:
        credit_reports_dir: folder of credit reports, one <borrower_id>.json each.
        employment_dir: folder of employment records, one <borrower_id>.json each.
        valuations_dir: folder of property valuations, one <borrower_id>.json each.
        submissions_dir: folder of underwriter reports, one <case_id>.txt each.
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


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings, loading them on the first call.

    Returns:
        The same Settings instance on every call.

    Raises:
        pydantic.ValidationError: if a configured folder doesn't exist.
    """
    return Settings()
