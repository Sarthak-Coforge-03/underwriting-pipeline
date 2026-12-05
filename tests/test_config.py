from pathlib import Path

import pytest
from pydantic import ValidationError

from underwriting_pipeline.config import Settings, get_settings


def test_settings_without_overrides_uses_repo_defaults(
    project_folder: Path,
) -> None:
    """No .env or variables: repo folders, cases/ and traces/ (need not exist yet), Foundry fast, LangSmith off, no fault."""
    settings = Settings()

    assert settings.model_dump() == {
        "credit_reports_dir": Path("data/mock/credit_reports"),
        "employment_dir": Path("data/mock/employment"),
        "valuations_dir": Path("data/mock/valuations"),
        "submissions_dir": Path("data/submissions"),
        "cases_dir": Path("cases"),
        "traces_dir": Path("traces"),
        "llm_provider": "anthropic_foundry",
        "llm_model": "claude-opus-5-5-fast",
        "anthropic_foundry_base_url": None,
        "anthropic_foundry_api_key": None,
        "langsmith_tracing": False,
        "langsmith_api_key": None,
        "langsmith_project": "mi-underwriting",
        "fault": None,
    }


def test_settings_env_variable_overrides_submissions_dir(
    project_folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """SUBMISSIONS_DIR=other/submissions replaces the default submissions folder."""
    other_submissions_dir = project_folder / "other" / "submissions"
    other_submissions_dir.mkdir(parents=True)
    monkeypatch.setenv("SUBMISSIONS_DIR", str(other_submissions_dir))

    settings = Settings()

    assert settings.submissions_dir == other_submissions_dir


def test_settings_reads_folders_from_dotenv_file(
    project_folder: Path,
) -> None:
    """A .env line VALUATIONS_DIR=custom/valuations sets the valuations folder."""
    (project_folder / "custom" / "valuations").mkdir(parents=True)
    dotenv_file = project_folder / ".env"
    dotenv_file.write_text("VALUATIONS_DIR=custom/valuations\n")

    settings = Settings()

    assert settings.valuations_dir == Path("custom/valuations")


def test_settings_missing_folder_raises_validation_error(
    project_folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CREDIT_REPORTS_DIR pointing at a folder that doesn't exist fails at load."""
    monkeypatch.setenv("CREDIT_REPORTS_DIR", "does/not/exist")

    with pytest.raises(ValidationError):
        Settings()


def test_settings_unpriced_llm_model_raises_validation_error(
    project_folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """LLM_MODEL=gpt-x has no price in PRICE_BY_MODEL, so loading settings fails at startup."""
    monkeypatch.setenv("LLM_MODEL", "gpt-x")

    with pytest.raises(ValidationError):
        Settings()


def test_settings_langsmith_tracing_without_key_raises_validation_error(
    project_folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """LANGSMITH_TRACING=true with no LANGSMITH_API_KEY fails at startup, not mid-run."""
    monkeypatch.setenv("LANGSMITH_TRACING", "true")

    with pytest.raises(ValidationError):
        Settings()


def test_settings_malformed_fault_raises_validation_error(
    project_folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """FAULT=bogus isn't stage:kind:frequency, so loading settings fails at startup."""
    monkeypatch.setenv("FAULT", "bogus")

    with pytest.raises(ValidationError):
        Settings()


def test_get_settings_called_twice_returns_same_instance(
    project_folder: Path,
) -> None:
    """get_settings() is cached, so two calls return the very same Settings object."""
    first_settings = get_settings()

    second_settings = get_settings()

    assert first_settings is second_settings
