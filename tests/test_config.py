from collections.abc import Iterator
from pathlib import Path

import pytest
from pydantic import ValidationError

from underwriting_pipeline.config import Settings, get_settings

FOLDER_ENVIRONMENT_VARIABLES = [
    "CREDIT_REPORTS_DIR",
    "EMPLOYMENT_DIR",
    "VALUATIONS_DIR",
    "SUBMISSIONS_DIR",
]
DEFAULT_FOLDERS = [
    Path("data/mock/credit_reports"),
    Path("data/mock/employment"),
    Path("data/mock/valuations"),
    Path("data/submissions"),
]


@pytest.fixture
def isolated_project_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Path]:
    """An empty project folder with the default data folders, as the working directory.

    Clears the folder variables and the settings cache, so no real .env or data/ is read.
    """
    monkeypatch.chdir(tmp_path)
    for default_folder in DEFAULT_FOLDERS:
        (tmp_path / default_folder).mkdir(parents=True)
    for variable_name in FOLDER_ENVIRONMENT_VARIABLES:
        monkeypatch.delenv(variable_name, raising=False)
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


def test_settings_without_overrides_uses_repo_data_folders(
    isolated_project_folder: Path,
) -> None:
    """With no .env and no variables set, every folder falls back to its repo default."""
    settings = Settings()

    assert settings.model_dump() == {
        "credit_reports_dir": Path("data/mock/credit_reports"),
        "employment_dir": Path("data/mock/employment"),
        "valuations_dir": Path("data/mock/valuations"),
        "submissions_dir": Path("data/submissions"),
    }


def test_settings_env_variable_overrides_submissions_dir(
    isolated_project_folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """SUBMISSIONS_DIR=other/submissions replaces the default submissions folder."""
    other_submissions_dir = isolated_project_folder / "other" / "submissions"
    other_submissions_dir.mkdir(parents=True)
    monkeypatch.setenv("SUBMISSIONS_DIR", str(other_submissions_dir))

    settings = Settings()

    assert settings.submissions_dir == other_submissions_dir


def test_settings_reads_folders_from_dotenv_file(
    isolated_project_folder: Path,
) -> None:
    """A .env line VALUATIONS_DIR=custom/valuations sets the valuations folder."""
    (isolated_project_folder / "custom" / "valuations").mkdir(parents=True)
    dotenv_file = isolated_project_folder / ".env"
    dotenv_file.write_text("VALUATIONS_DIR=custom/valuations\n")

    settings = Settings()

    assert settings.valuations_dir == Path("custom/valuations")


def test_settings_missing_folder_raises_validation_error(
    isolated_project_folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CREDIT_REPORTS_DIR pointing at a folder that doesn't exist fails at load."""
    monkeypatch.setenv("CREDIT_REPORTS_DIR", "does/not/exist")

    with pytest.raises(ValidationError):
        Settings()


def test_get_settings_called_twice_returns_same_instance(
    isolated_project_folder: Path,
) -> None:
    """get_settings() is cached, so two calls return the very same Settings object."""
    first_settings = get_settings()

    second_settings = get_settings()

    assert first_settings is second_settings
