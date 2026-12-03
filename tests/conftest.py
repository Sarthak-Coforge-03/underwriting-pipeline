"""Fixtures shared by every test module."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from underwriting_pipeline.config import (
    DEFAULT_CREDIT_REPORTS_DIR,
    DEFAULT_EMPLOYMENT_DIR,
    DEFAULT_SUBMISSIONS_DIR,
    DEFAULT_VALUATIONS_DIR,
    get_settings,
)

DEFAULT_DATA_FOLDERS = [
    DEFAULT_CREDIT_REPORTS_DIR,
    DEFAULT_EMPLOYMENT_DIR,
    DEFAULT_VALUATIONS_DIR,
    DEFAULT_SUBMISSIONS_DIR,
]
FOLDER_ENVIRONMENT_VARIABLES = [
    "CREDIT_REPORTS_DIR",
    "EMPLOYMENT_DIR",
    "VALUATIONS_DIR",
    "SUBMISSIONS_DIR",
]


@pytest.fixture
def project_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """An empty project folder with the default data folders, as the working directory.

    Clears the folder variables and the settings cache, so no real .env or data/ is read.
    """
    monkeypatch.chdir(tmp_path)
    for default_data_folder in DEFAULT_DATA_FOLDERS:
        (tmp_path / default_data_folder).mkdir(parents=True)
    for variable_name in FOLDER_ENVIRONMENT_VARIABLES:
        monkeypatch.delenv(variable_name, raising=False)
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()
