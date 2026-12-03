"""Where each model call's metadata line goes (J-37, D-221).

``ModelClient.complete`` writes exactly one ``TraceMeta`` line per call. The app binds the club of the
request around its model work with :func:`trace_to`, so the line lands in that club's file, the one the
usage reports and the monitoring exporter read. A call made with no club bound (evaluation and setup
scripts) goes to ``CLUBOPS_TRACE_PATH``. A line holds metadata only, never request or answer text.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from clubops.contracts.common import ErrorCode, Status, TraceMeta
from clubops.tracing import JsonlTracer

TraceSink = Callable[[TraceMeta, Status, ErrorCode | None], None]

_SINK: ContextVar[TraceSink | None] = ContextVar("clubops_trace_sink", default=None)


@contextmanager
def trace_to(sink: TraceSink) -> Iterator[None]:
    """Model calls made inside this block are traced to ``sink`` (this thread or task only)."""
    token = _SINK.set(sink)
    try:
        yield
    finally:
        _SINK.reset(token)


def write(fallback: Path, trace: TraceMeta, status: Status, error: ErrorCode | None) -> None:
    sink = _SINK.get()
    if sink is None:
        JsonlTracer(fallback).record(trace, status, error)
    else:
        sink(trace, status, error)
