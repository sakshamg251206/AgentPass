"""OpenTelemetry spans exported as JSON lines (one span per line).

Span tree per simulation:
  simulation (task_id, trial, seed, condition)
    agent.turn (input kind, tool results seen, output tool calls / text)
      llm.call (model, cache hit, tokens, latency)   <- from agentpass.llm.cache
      tool.call (name, arguments)                    <- one per emitted tool call
      i1.repair (errors, repaired)                   <- only for the I1 condition
    llm.call                                          <- user simulator / NL judge calls
Spans are written synchronously (SimpleSpanProcessor), so a crash loses nothing.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Sequence
from pathlib import Path
from typing import IO

from opentelemetry import trace
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult


def span_to_dict(s: ReadableSpan) -> dict[str, object]:
    ctx = s.get_span_context()
    assert ctx is not None
    return {
        "name": s.name,
        "trace_id": format(ctx.trace_id, "032x"),
        "span_id": format(ctx.span_id, "016x"),
        "parent_id": format(s.parent.span_id, "016x") if s.parent else None,
        "start_ns": s.start_time,
        "end_ns": s.end_time,
        "status": s.status.status_code.name,
        "attributes": dict(s.attributes or {}),
        "events": [
            {"name": e.name, "attributes": dict(e.attributes or {})} for e in s.events
        ],
    }


class JsonlExporter(SpanExporter):
    """Appends spans to a file. The path can be switched between simulations."""

    def __init__(self) -> None:
        self._fh: IO[str] | None = None
        self._lock = threading.Lock()

    def open(self, path: Path) -> None:
        with self._lock:
            if self._fh:
                self._fh.close()
            path.parent.mkdir(parents=True, exist_ok=True)
            self._fh = path.open("w")

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        with self._lock:
            if self._fh is not None:
                for s in spans:
                    self._fh.write(json.dumps(span_to_dict(s), default=str) + "\n")
                self._fh.flush()
        return SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        with self._lock:
            if self._fh:
                self._fh.close()
                self._fh = None


_exporter: JsonlExporter | None = None


def setup() -> JsonlExporter:
    """Install a global tracer provider once per process and return its exporter."""
    global _exporter
    if _exporter is None:
        _exporter = JsonlExporter()
        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(_exporter))
        trace.set_tracer_provider(provider)
    return _exporter


def read_spans(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
