"""Where each model call's metadata line goes (J-37, D-222).

``ModelClient.complete`` writes exactly one ``TraceMeta`` line per call. The app binds the club of the
request around its model work with :func:`trace_to`, so the line lands in that club's file, the one the
usage reports and the monitoring exporter read. A call made with no club bound (evaluation and setup
scripts) goes to ``CLUBOPS_TRACE_PATH``. A line holds metadata only, never request or answer text.

The planner also names its run with :func:`for_run`, so every model call inside carries the ``run_id``, and
writes its own request, tool and final-state lines to the same file with :func:`write_event` (D-240).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from clubops.contracts.agent import RunEvent
from clubops.contracts.common import ErrorCode, Status, TraceMeta
from clubops.tracing import JsonlTracer

LOG = logging.getLogger(__name__)

TraceSink = Callable[[TraceMeta, Status, ErrorCode | None], None]
EventSink = Callable[[RunEvent], None]

_SINK: ContextVar[TraceSink | None] = ContextVar("clubops_trace_sink", default=None)
_EVENTS: ContextVar[EventSink | None] = ContextVar("clubops_trace_events", default=None)
_RUN: ContextVar[str | None] = ContextVar("clubops_trace_run", default=None)


@contextmanager
def trace_to(sink: TraceSink, events: EventSink | None = None) -> Iterator[None]:
    """Model calls made inside this block are traced to ``sink``, and a planner run's own lines to ``events``
    (this thread or task only)."""
    token, events_token = _SINK.set(sink), _EVENTS.set(events)
    try:
        yield
    finally:
        _SINK.reset(token)
        _EVENTS.reset(events_token)


@contextmanager
def for_run(run_id: str) -> Iterator[None]:
    """Model calls made inside this block belong to this planner run (this thread or task only)."""
    token = _RUN.set(run_id)
    try:
        yield
    finally:
        _RUN.reset(token)


def current_run() -> str | None:
    return _RUN.get()


def write_event(fallback: Path | None, build: Callable[[], RunEvent]) -> None:
    """Write one planner line where this run's model lines go: the bound sink, else ``fallback``. A line that
    cannot be built or written never breaks the run, and the log names no content."""
    try:
        if _SINK.get() is not None:
            sink = _EVENTS.get()
            if sink is not None:
                sink(build())
        elif fallback is not None:
            JsonlTracer(fallback).event(build())
    except Exception as err:  # the error's type only: its message could quote a value
        LOG.warning("planner trace line not written (%s)", type(err).__name__)


def write(fallback: Path, trace: TraceMeta, status: Status, error: ErrorCode | None) -> None:
    sink = _SINK.get()
    if sink is None:
        JsonlTracer(fallback).record(trace, status, error)
    else:
        sink(trace, status, error)
