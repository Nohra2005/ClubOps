"""Privacy and rotation regressions for the production monitoring reader."""

import json
import os
import threading
import urllib.error
import urllib.request
from datetime import UTC, datetime
from decimal import Decimal
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from clubops.contracts.common import TraceMeta
from clubops.reports.live_http import MAX_LINE, HttpMetrics, LogTail
from clubops.reports.live_metrics import Observer, handler
from clubops.reports.live_usage import usage_metrics


def test_aggregate_cache_does_not_delay_log_ingestion(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from clubops.reports import live_metrics

    tick = [100.0]
    calls: list[float] = []

    def aggregate(*args: object) -> str:
        calls.append(tick[0])
        return "clubops_reports_read_ok 1\n"

    monkeypatch.setattr(live_metrics.time, "monotonic", lambda: tick[0])
    monkeypatch.setattr(live_metrics, "usage_metrics", aggregate)
    log = tmp_path / "requests.jsonl"
    log.write_bytes(row())
    observer = Observer(log, tmp_path)
    try:
        observer.refresh()
        with log.open("ab") as stream:
            stream.write(row())
        tick[0] += 5
        observer.refresh()
        assert calls == [100.0]
        assert sum(observer.http.counts.values()) == 2
        tick[0] += 25
        observer.refresh()
        assert calls == [100.0, 130.0]
    finally:
        observer.tail.close()


def row(**changes: object) -> bytes:
    return (
        json.dumps(dict(monitor_route="me", monitor_method="GET", status=401, duration=0.25) | changes).encode() + b"\n"
    )


@pytest.mark.parametrize(
    "changes",
    [
        dict(status=True),
        dict(status=999),
        dict(duration=-1),
        dict(duration=float("nan")),
        dict(monitor_route="private@example.test"),
        dict(monitor_method="SECRET"),
        dict(monitor_route=[]),
    ],
)
def test_invalid_records_never_become_labels(changes: dict[str, object]) -> None:
    metrics = HttpMetrics()
    assert not metrics.observe(row(**changes))
    assert not metrics.counts
    assert metrics.rejected == 1


def test_payload_and_unknown_fields_are_not_exported() -> None:
    metrics = HttpMetrics()
    assert metrics.observe(
        row(
            request={"uri": "/secret?token=private-token", "email": "private@example.test"},
            body="private prompt",
            headers={"Cookie": "private-token"},
        )
    )
    rendered = metrics.render()
    for forbidden in ["private", "email", "Cookie", "prompt", "secret", "uri"]:
        assert forbidden not in rendered
    assert 'route="me",method="GET",status="401"' in rendered
    assert 'le="0.25"} 1' in rendered


def test_partial_rows_rotation_and_truncation(tmp_path: Path) -> None:
    path = tmp_path / "access.jsonl"
    metrics, tail = HttpMetrics(), LogTail(path)
    assert not tail.poll(metrics)
    path.write_bytes(row()[:10])
    assert tail.poll(metrics)
    assert not metrics.counts
    with path.open("ab") as f:
        f.write(row()[10:])
    tail.poll(metrics)
    assert sum(metrics.counts.values()) == 1
    if os.name == "nt":
        tail.close()  # Windows denies renaming open handles; Linux CI exercises live rotation.
    path.rename(tmp_path / "old.jsonl")
    path.write_bytes(row())
    tail.poll(metrics)
    assert sum(metrics.counts.values()) == 2
    path.write_bytes(b"\n")
    tail.poll(metrics)
    tail.close()


def test_oversized_and_malformed_rows_are_bounded(tmp_path: Path) -> None:
    path = tmp_path / "access.jsonl"
    path.write_bytes(b"x" * (MAX_LINE * 3) + b"\n" + row() + b"invalid\n")
    metrics, tail = HttpMetrics(), LogTail(path)
    tail.poll(metrics)
    tail.close()
    assert sum(metrics.counts.values()) == 1
    assert metrics.rejected == 2


def test_missing_detailed_metrics_are_not_measured_zero(tmp_path: Path) -> None:
    payload = usage_metrics(tmp_path, datetime.now(UTC))
    assert "clubops_detailed_model_metrics_available 0" in payload
    assert "clubops_month_model_calls" not in payload
    assert "clubops_month_cost_per_successful_plan_usd" not in payload


def test_corrupt_reports_suppress_partial_totals(tmp_path: Path) -> None:
    folder = tmp_path / "reports" / "synthetic-club"
    folder.mkdir(parents=True)
    (folder / "runs.jsonl").write_text("private invalid text")
    payload = usage_metrics(tmp_path, datetime.now(UTC))
    assert "clubops_reports_read_ok 0" in payload
    assert "private" not in payload
    assert "clubops_month_recorded_runs" not in payload


def test_observer_has_only_aggregates(tmp_path: Path) -> None:
    path = tmp_path / "access.jsonl"
    path.write_bytes(row())
    observer = Observer(path, tmp_path)
    observer.refresh()
    observer.tail.close()
    assert b"clubops_access_log_read_ok 1" in observer.payload
    assert b"clubops_observer_ready 1" in observer.payload


def test_recorded_usage_is_aggregated_without_run_club_or_private_feature_labels(tmp_path: Path) -> None:
    folder = tmp_path / "reports" / "synthetic-club"
    folder.mkdir(parents=True)
    at = datetime(2026, 11, 30, tzinfo=UTC)
    record = {
        "run_id": "run-private-synthetic",
        "observed_at": at.isoformat(),
        "status": "done",
        "steps_used": 2,
        "cost_usd": "0.03",
    }
    (folder / "runs.jsonl").write_text(json.dumps(record) + "\n")
    trace = TraceMeta(
        trace_id="trace-private-synthetic",
        capability="private-feature",
        capability_version="0.3.0",
        started_at=at,
        latency_ms=200,
        tokens_in=100,
        tokens_out=20,
        cost_usd=Decimal("0.03"),
        retries=1,
    )
    (folder / "traces.jsonl").write_text(
        json.dumps(trace.model_dump(mode="json") | {"status": "ok", "error": None}) + "\n"
    )
    payload = usage_metrics(tmp_path, at)
    assert "clubops_month_cost_usd 0.03" in payload
    assert "clubops_month_cost_per_successful_plan_usd 0.03" in payload
    assert "clubops_detailed_model_metrics_available 1" in payload
    assert 'clubops_month_model_tokens_in{feature="other"} 100' in payload
    assert "synthetic" not in payload and "private" not in payload


def test_metrics_http_endpoint_exposes_only_cached_metrics(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "log.jsonl"
    path.write_bytes(row())
    observer = Observer(path, tmp_path)
    observer.refresh()
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler(observer))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        with urllib.request.urlopen(base + "/metrics", timeout=2) as response:  # noqa: S310 - fixed loopback
            assert response.status == 200
            assert b"clubops_http_requests_total" in response.read()
        with pytest.raises(urllib.error.HTTPError) as denied:
            urllib.request.urlopen(base + "/private?secret=synthetic", timeout=2)  # noqa: S310 - fixed loopback
        assert denied.value.code == 404
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
        observer.tail.close()
    assert "synthetic" not in capsys.readouterr().err
