from pathlib import Path

import pytest
from langsmith.utils import tracing_is_enabled
from pydantic import SecretStr

from underwriting_pipeline.config import Settings
from underwriting_pipeline.telemetry.langsmith import (
    build_run_config,
    langsmith_tracing,
)


def test_langsmith_tracing_off_in_settings_beats_environment_variable(
    project_folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Settings say off, so tracing stays off even with LANGSMITH_TRACING=true in the environment."""
    settings = Settings()
    monkeypatch.setenv("LANGSMITH_TRACING", "true")

    with langsmith_tracing(settings):
        is_enabled = tracing_is_enabled()

    assert is_enabled is False


def test_langsmith_tracing_on_with_key_enables_tracing(project_folder: Path) -> None:
    """Tracing on with a key turns LangSmith tracing on inside the block (no network call)."""
    settings = Settings(
        langsmith_tracing=True, langsmith_api_key=SecretStr("dummy-key")
    )

    with langsmith_tracing(settings):
        is_enabled = tracing_is_enabled()

    assert is_enabled is True


def test_build_run_config_tags_the_run_with_its_case_id() -> None:
    """MI-003's graph run is named "case MI-003" and tagged so it can be found in LangSmith."""
    run_config = build_run_config("MI-003")

    assert run_config == {
        "run_name": "case MI-003",
        "tags": ["MI-003"],
        "metadata": {"case_id": "MI-003"},
    }
