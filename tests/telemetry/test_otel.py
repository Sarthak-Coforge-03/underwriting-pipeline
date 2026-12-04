import json
from pathlib import Path

from underwriting_pipeline.telemetry.otel import build_tracer_provider


def _read_span_names_and_attributes(traces_file: Path) -> list[dict[str, object]]:
    """Read the traces file and keep only each span's name and attributes, one dict per line.

    Args:
        traces_file: a JSON-lines file written by the span exporter.

    Returns:
        One {"name": ..., "attributes": ...} dict per line, in file order.
    """
    names_and_attributes = []
    for line in traces_file.read_text(encoding="utf-8").splitlines():
        written_span = json.loads(line)
        names_and_attributes.append(
            {"name": written_span["name"], "attributes": written_span["attributes"]}
        )
    return names_and_attributes


def test_build_tracer_provider_writes_finished_span_as_one_json_line(
    tmp_path: Path,
) -> None:
    """One ended span "agent.intake" with case_id MI-003 becomes one JSON line holding both."""
    traces_file = tmp_path / "otel.jsonl"
    tracer_provider = build_tracer_provider(traces_file)
    tracer = tracer_provider.get_tracer(__name__)

    with tracer.start_as_current_span("agent.intake") as span:
        span.set_attribute("case_id", "MI-003")

    assert _read_span_names_and_attributes(traces_file) == [
        {"name": "agent.intake", "attributes": {"case_id": "MI-003"}}
    ]


def test_build_tracer_provider_missing_folder_is_created(tmp_path: Path) -> None:
    """A traces file inside a folder that doesn't exist yet is still written after one span."""
    traces_file = tmp_path / "traces" / "otel.jsonl"
    tracer_provider = build_tracer_provider(traces_file)
    tracer = tracer_provider.get_tracer(__name__)

    with tracer.start_as_current_span("agent.intake"):
        pass

    assert traces_file.exists()
