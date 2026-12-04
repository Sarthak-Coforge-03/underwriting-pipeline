"""OpenTelemetry tracer provider that writes every finished span to a JSON-lines file.

Once configure_telemetry() sets it as the global provider, the Anthropic SDK adds its own
span to each Claude call without any change to the adapter.
"""

from collections.abc import Sequence
from pathlib import Path

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import (
    SimpleSpanProcessor,
    SpanExporter,
    SpanExportResult,
)

SERVICE_NAME = "underwriting-pipeline"
DEFAULT_OTEL_TRACES_FILE = Path("traces/otel.jsonl")


class JsonLinesFileSpanExporter(SpanExporter):
    """Appends each finished span to a file as one line of JSON.

    The file is opened per export, so no handle stays open and nothing needs closing at exit.

    Attributes:
        traces_file: the file spans are appended to, e.g. traces/otel.jsonl.
    """

    def __init__(self, traces_file: Path) -> None:
        """Set the file to append to.

        Args:
            traces_file: path of the JSON-lines file; its folder is created on first export.
        """
        self.traces_file = traces_file

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        """Append one JSON line per span.

        Args:
            spans: the spans that just ended.

        Returns:
            SpanExportResult.SUCCESS once every line is written.
        """
        self.traces_file.parent.mkdir(parents=True, exist_ok=True)
        with self.traces_file.open("a", encoding="utf-8") as traces:
            for span in spans:
                traces.write(span.to_json(indent=None) + "\n")
        return SpanExportResult.SUCCESS


def build_tracer_provider(traces_file: Path) -> TracerProvider:
    """Build a tracer provider whose spans are written to traces_file as they end.

    Doesn't set the global provider, so tests can each build their own.

    Args:
        traces_file: where spans go, e.g. DEFAULT_OTEL_TRACES_FILE.

    Returns:
        A TracerProvider tagged with SERVICE_NAME, writing through a JsonLinesFileSpanExporter.
    """
    resource = Resource.create({"service.name": SERVICE_NAME})
    tracer_provider = TracerProvider(resource=resource)
    # Simple, not batch: a CLI run is short, and writing each span as it ends
    # means nothing is lost when the process exits.
    span_processor = SimpleSpanProcessor(JsonLinesFileSpanExporter(traces_file))
    tracer_provider.add_span_processor(span_processor)
    return tracer_provider


def configure_telemetry(
    traces_file: Path = DEFAULT_OTEL_TRACES_FILE,
) -> TracerProvider:
    """Make a file-writing tracer provider the process-wide one; call once, at start-up.

    Args:
        traces_file: where spans go; default traces/otel.jsonl.

    Returns:
        The provider now set as the global tracer provider.
    """
    tracer_provider = build_tracer_provider(traces_file)
    trace.set_tracer_provider(tracer_provider)
    return tracer_provider
