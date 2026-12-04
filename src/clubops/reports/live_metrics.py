"""Internal Prometheus endpoint; reads sanitized logs and reporting metadata only."""

from __future__ import annotations

import argparse
import threading
import time
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from clubops.reports.live_http import HttpMetrics, LogTail
from clubops.reports.live_inventory import inventory_metrics
from clubops.reports.live_usage import usage_metrics


class Observer:
    def __init__(self, log: Path, data_dir: Path) -> None:
        self.tail = LogTail(log)
        self.data_dir = data_dir
        self.http = HttpMetrics()
        self.payload = b"clubops_observer_ready 0\n"
        self.lock = threading.Lock()
        self.aggregate_payload = ""
        self.aggregate_refresh = float("-inf")

    def refresh(self) -> None:
        log_ok = self.tail.poll(self.http)
        now = datetime.now(UTC)
        tick = time.monotonic()
        if tick - self.aggregate_refresh >= 30:
            try:
                usage = usage_metrics(self.data_dir, now)
            except (OSError, ValueError):
                usage = "clubops_reports_read_ok 0\nclubops_detailed_model_metrics_available 0\n"
            self.aggregate_payload = (
                usage
                + inventory_metrics(self.data_dir, now)
                + f"clubops_aggregates_last_refresh_seconds {now.timestamp():.3f}\n"
            )
            self.aggregate_refresh = tick
        payload = (
            self.http.render() + self.aggregate_payload + f"clubops_access_log_read_ok {int(log_ok)}\n"
            f"clubops_observer_last_refresh_seconds {now.timestamp():.3f}\nclubops_observer_ready 1\n"
        ).encode("ascii")
        with self.lock:
            self.payload = payload


def handler(observer: Observer) -> type[BaseHTTPRequestHandler]:
    class MetricsHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path not in ("/metrics", "/health"):
                self.send_error(404)
                return
            with observer.lock:
                body = observer.payload if self.path == "/metrics" else b"ok\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            pass  # No URL, peer address, headers or exception diagnostics in logs.

    return MetricsHandler


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--listen", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9464)
    args = parser.parse_args()
    observer = Observer(args.log, args.data_dir)
    observer.refresh()

    def refresh() -> None:
        while True:
            time.sleep(5)
            observer.refresh()

    threading.Thread(target=refresh, daemon=True).start()
    server = ThreadingHTTPServer((args.listen, args.port), handler(observer))
    try:
        server.serve_forever()
    finally:
        server.server_close()
        observer.tail.close()


if __name__ == "__main__":
    main()
