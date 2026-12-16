"""OpenTelemetry. Spans are always created (so logs carry a trace id) and exported only if configured."""
from contextlib import contextmanager

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import Status, StatusCode

_tracer = trace.get_tracer("forge")


def setup_tracing(export: bool) -> None:
    provider = TracerProvider(resource=Resource.create({"service.name": "forge"}))
    if export:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))  # reads OTEL_EXPORTER_OTLP_*
    trace.set_tracer_provider(provider)


@contextmanager
def span(name: str, attributes: dict | None = None):
    # exception messages can carry secrets, so only the exception type is recorded
    with _tracer.start_as_current_span(
        name, attributes=attributes, record_exception=False, set_status_on_exception=False
    ) as current:
        try:
            yield current
        except Exception as e:
            current.set_status(Status(StatusCode.ERROR, type(e).__name__))
            raise
