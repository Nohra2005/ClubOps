"""Bounded HTTP aggregates from the web server's sanitized access log."""

from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path
from typing import BinaryIO

ROUTES = frozenset(
    {
        "me",
        "auth",
        "events",
        "event",
        "plan",
        "approve-plan",
        "runs",
        "run-answer",
        "run-continue",
        "tasks",
        "chat-ask",
        "chat-teach",
        "review",
        "calendar",
        "calendar-connect",
        "calendar-callback",
        "calendar-sync",
        "knowledge",
        "handover",
        "setup",
        "cabinet",
        "roles",
        "club-requests",
        "documents",
        "usage",
        "inbox",
        "inbox-fetch",
        "gmail-connect",
        "gmail-callback",
        "other",
    }
)
METHODS = frozenset({"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "OTHER"})
BUCKETS = (0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0)
MAX_LINE = 16_384


class HttpMetrics:
    """Never retain a request, URL, header, body, address, ID or exception message."""

    def __init__(self) -> None:
        self.counts: Counter[tuple[str, str, str]] = Counter()
        self.sums: Counter[tuple[str, str, str]] = Counter()
        self.buckets: Counter[tuple[str, str, str, float]] = Counter()
        self.rejected = 0

    def observe(self, line: bytes) -> bool:
        try:
            if len(line) > MAX_LINE:
                raise ValueError
            value = json.loads(line)
            route, method = value["monitor_route"], value["monitor_method"]
            code, duration = value["status"], value["duration"]
            if route not in ROUTES or method not in METHODS:
                raise ValueError
            if type(code) is not int or not 100 <= code <= 599:
                raise ValueError
            if type(duration) not in (int, float) or not math.isfinite(duration) or not 0 <= duration <= 3600:
                raise ValueError
        except (ValueError, TypeError, KeyError, UnicodeError):
            self.rejected += 1
            return False
        key = route, method, str(code)
        self.counts[key] += 1
        self.sums[key] += duration
        for upper in BUCKETS:
            self.buckets[*key, upper] += duration <= upper
        return True

    def render(self) -> str:
        lines = [
            "# HELP clubops_http_requests_total Completed API requests since observer start.",
            "# TYPE clubops_http_requests_total counter",
            "# HELP clubops_http_request_duration_seconds End-to-end API duration at the web proxy.",
            "# TYPE clubops_http_request_duration_seconds histogram",
        ]
        for key, count in sorted(self.counts.items()):
            route, method, status = key
            labels = f'route="{route}",method="{method}",status="{status}"'
            lines.append(f"clubops_http_requests_total{{{labels}}} {count}")
            for upper in BUCKETS:
                lines.append(
                    f'clubops_http_request_duration_seconds_bucket{{{labels},le="{upper:g}"}} '
                    f"{self.buckets[*key, upper]}"
                )
            lines.extend(
                [
                    f'clubops_http_request_duration_seconds_bucket{{{labels},le="+Inf"}} {count}',
                    f"clubops_http_request_duration_seconds_count{{{labels}}} {count}",
                    f"clubops_http_request_duration_seconds_sum{{{labels}}} {self.sums[key]:.9g}",
                ]
            )
        lines.append(f"clubops_http_rejected_records_total {self.rejected}")
        return "\n".join(lines) + "\n"


class LogTail:
    """Keep the old inode open through rotation; discard incomplete/oversized rows."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.stream: BinaryIO | None = None
        self.identity: tuple[int, int] | None = None
        self.pending = b""
        self.dropping = False

    def close(self) -> None:
        if self.stream:
            self.stream.close()
        self.stream = None

    def _drain(self, metrics: HttpMetrics) -> None:
        if self.stream is None:
            return
        while chunk := self.stream.read(MAX_LINE):
            for part in chunk.splitlines(keepends=True):
                finished = part.endswith(b"\n")
                if not self.dropping:
                    self.pending += part
                    if len(self.pending) > MAX_LINE:
                        metrics.rejected += 1
                        self.pending, self.dropping = b"", True
                    elif finished:
                        metrics.observe(self.pending)
                        self.pending = b""
                if finished:
                    self.dropping = False

    def poll(self, metrics: HttpMetrics) -> bool:
        self._drain(metrics)
        if self.path.is_symlink():
            return False
        try:
            stat = self.path.stat()
            identity = stat.st_dev, stat.st_ino
            if identity != self.identity:
                self.close()
                self.stream = self.path.open("rb")
                self.identity = identity
                self.pending, self.dropping = b"", False
            elif self.stream and stat.st_size < self.stream.tell():
                self.stream.seek(0)
                self.pending, self.dropping = b"", False
            self._drain(metrics)
            return True
        except OSError:
            return False
