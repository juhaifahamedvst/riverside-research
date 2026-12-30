"""A watch on every step (Chapter 83). Names and numbers go in, but never a reader's card."""

import json
import os
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any

from ollama import ChatResponse
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    SimpleSpanProcessor,
    SpanExporter,
    SpanExportResult,
)

from research.settings import settings

FILE = Path("traces") / f"{os.getpid()}.jsonl"


class ToFile(SpanExporter):
    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        FILE.parent.mkdir(exist_ok=True)
        with FILE.open("a", encoding="utf-8") as file:
            for span in spans:
                assert span.context and span.start_time and span.end_time
                row = {
                    "trace": trace.format_trace_id(span.context.trace_id),
                    "step": span.name,
                    "start": span.start_time / 1e9,
                    "seconds": round((span.end_time - span.start_time) / 1e9, 3),
                    **(span.attributes or {}),
                }
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
        return SpanExportResult.SUCCESS


@lru_cache
def tracer() -> trace.Tracer:
    about = Resource.create({"service.name": "research", "service.version": settings().version})
    provider = TracerProvider(resource=about)
    provider.add_span_processor(SimpleSpanProcessor(ToFile()))
    if settings().traces == "langfuse":  # its own address and keys come from the environment
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    return provider.get_tracer("research")


@contextmanager
def step(name: str) -> Iterator[trace.Span]:
    with tracer().start_as_current_span(name) as span:
        yield span


def note(span: trace.Span, **facts: Any) -> None:
    span.set_attributes({f"research.{name}": value for name, value in facts.items()})


def note_model(span: trace.Span, reply: ChatResponse) -> None:
    """Tokens and seconds. The field names come from OpenTelemetry's rules for AI programs."""
    read, wrote = (reply.prompt_eval_duration or 0) / 1e9, (reply.eval_duration or 0) / 1e9
    span.set_attributes(
        {
            "gen_ai.operation.name": "chat",
            "gen_ai.provider.name": "ollama",
            "gen_ai.request.model": settings().model,
            "gen_ai.usage.input_tokens": reply.prompt_eval_count or 0,
            "gen_ai.usage.output_tokens": reply.eval_count or 0,
            "gen_ai.response.finish_reasons": [reply.done_reason or "unknown"],
            "research.seconds_reading": round(read, 2),
            "research.seconds_writing": round(wrote, 2),
        }
    )
