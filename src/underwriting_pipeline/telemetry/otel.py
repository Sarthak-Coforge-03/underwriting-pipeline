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
from opentelemetry.trace import Span

from underwriting_pipeline.models.attempt import AttemptRecord

SERVICE_NAME = "underwriting-pipeline"
TRACER_NAME = "underwriting_pipeline"
# One run is one trace: a case span, with one child span per agent stage, under
# which the Anthropic SDK nests its own span for the Claude call.
CASE_SPAN_NAME = "pipeline.case"
STAGE_SPAN_NAME_PREFIX = "pipeline.stage."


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
        traces_file: where spans go, e.g. settings.otel_traces_file.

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


def configure_telemetry(traces_file: Path) -> TracerProvider:
    """Make a file-writing tracer provider the process-wide one; call once, at start-up.

    Args:
        traces_file: where spans go, e.g. settings.otel_traces_file.

    Returns:
        The provider now set as the global tracer provider.
    """
    tracer_provider = build_tracer_provider(traces_file)
    trace.set_tracer_provider(tracer_provider)
    return tracer_provider


def set_attempt_attributes(stage_span: Span, attempt_record: AttemptRecord) -> None:
    """Copy a stage's trace record numbers onto its span, so the span alone shows them.

    Args:
        stage_span: the agent stage's span, still open.
        attempt_record: that stage's finished trace record.

    Returns:
        None.

    Side effects:
        Sets attempt_number, outcome, input_tokens, output_tokens, cost_usd and
        duration_ms on the span, plus model and error when they're set.
    """
    stage_span.set_attribute("attempt_number", attempt_record.attempt_number)
    stage_span.set_attribute("outcome", attempt_record.outcome)
    # OpenTelemetry attributes can't be None, so absent values are left off the span.
    if attempt_record.model is not None:
        stage_span.set_attribute("model", attempt_record.model)
    if attempt_record.error is not None:
        stage_span.set_attribute("error", attempt_record.error)
    stage_span.set_attribute("input_tokens", attempt_record.input_tokens)
    stage_span.set_attribute("output_tokens", attempt_record.output_tokens)
    stage_span.set_attribute("cost_usd", attempt_record.cost_usd)
    stage_span.set_attribute("duration_ms", attempt_record.duration_ms)
