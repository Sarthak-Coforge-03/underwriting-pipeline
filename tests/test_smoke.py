import pytest

from underwriting_pipeline import main


def test_main_runs_prints_greeting(capsys: pytest.CaptureFixture[str]) -> None:
    """Smoke test: the package imports and main() prints its greeting.

    Gives pytest a real test so the Stop hook checks something.
    """
    main()

    captured_output = capsys.readouterr()
    assert captured_output.out == "Hello from underwriting-pipeline!\n"
