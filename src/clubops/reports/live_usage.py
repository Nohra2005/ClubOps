"""Monthly aggregate gauges from the existing reporting contract, without club labels."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from clubops.contracts.common import ClubId
from clubops.reports.runs import BEIRUT, read_runs, summarize_runs
from clubops.reports.traces import summarize_traces

FEATURES = frozenset(
    {
        "plan-event",
        "ask",
        "chat-ask",
        "capture",
        "verify",
        "draft",
        "learn",
        "apply-rules",
        "search-memory",
    }
)
MAX_REPORT_BYTES = 16 * 1024 * 1024


def usage_metrics(data_dir: Path, now: datetime) -> str:
    month = now.astimezone(BEIRUT).strftime("%Y-%m")
    totals: dict[str, float] = defaultdict(float)
    statuses: Counter[str] = Counter()
    features: dict[str, dict[str, float]] = {}
    ok, detailed = True, False
    root = data_dir / "reports"
    if root.is_symlink():
        return "clubops_reports_read_ok 0\nclubops_detailed_model_metrics_available 0\n"
    folders = sorted(root.iterdir()) if root.is_dir() else []
    if len(folders) > 100:
        return "clubops_reports_read_ok 0\nclubops_detailed_model_metrics_available 0\n"
    for folder in folders:
        try:
            TypeAdapter(ClubId).validate_python(folder.name)
            if folder.is_symlink() or not folder.is_dir():
                raise ValueError
            for name in ("runs.jsonl", "traces.jsonl"):
                path = folder / name
                if path.is_symlink() or (path.exists() and path.stat().st_size > MAX_REPORT_BYTES):
                    raise ValueError
            runs = read_runs(folder / "runs.jsonl")
            summary = summarize_runs(runs, month)
            for key in ("recorded_runs", "successful_plans", "failed_runs", "planner_steps", "cost_usd"):
                totals[key] += float(summary[key] or 0)
            latest = {run.run_id: run for run in runs}
            for run in latest.values():
                if run.observed_at.astimezone(BEIRUT).strftime("%Y-%m") == month:
                    statuses[run.status.value] += 1
            for row in summarize_traces(folder / "traces.jsonl", month):
                detailed = True
                feature = str(row["name"])
                feature = feature if feature in FEATURES else "other"
                target = features.setdefault(feature, defaultdict(float))
                for key in ("calls", "tokens_in", "tokens_out", "latency_ms", "retries", "failures", "cost_usd"):
                    target[key] += float(row[key])
        except (OSError, ValueError, ValidationError):
            ok = False
    lines = [f"clubops_reports_read_ok {int(ok)}", f"clubops_detailed_model_metrics_available {int(detailed and ok)}"]
    if not ok:
        return "\n".join(lines) + "\n"
    for key in ("recorded_runs", "successful_plans", "failed_runs", "planner_steps", "cost_usd"):
        lines.extend([f"# TYPE clubops_month_{key} gauge", f"clubops_month_{key} {totals[key]:.12g}"])
    if totals["successful_plans"]:
        lines.append(
            f"clubops_month_cost_per_successful_plan_usd {totals['cost_usd'] / totals['successful_plans']:.12g}"
        )
    for status in ("running", "waiting_for_user", "done", "at_limit", "failed"):
        lines.append(f'clubops_month_runs{{outcome="{status}"}} {statuses[status]}')
    for feature, values in sorted(features.items()):
        for key, value in sorted(values.items()):
            # Trace and planner spend overlap; deliberately different metric families.
            lines.append(f'clubops_month_model_{key}{{feature="{feature}"}} {value:.12g}')
    return "\n".join(lines) + "\n"
