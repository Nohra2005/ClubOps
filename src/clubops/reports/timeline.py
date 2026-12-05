"""One planner run's timeline from a trace file: request, model calls, tool steps, final state (D-240).

Reads metadata only. Model-call lines written before D-240 have no ``run_id``, so they belong to no run.
A damaged line is counted and skipped: the timeline is what someone reads when something has gone wrong.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from pydantic import TypeAdapter

from clubops.contracts.agent import RequestTrace, RunEvent, RunTrace, ToolTrace, TraceDetail
from clubops.contracts.common import ErrorCode, Status, TraceMeta

_EVENT: TypeAdapter[RunEvent] = TypeAdapter(RunEvent)


@dataclass(frozen=True)
class ModelCall:
    trace: TraceMeta
    status: Status
    error: ErrorCode | None


Line = ModelCall | RequestTrace | ToolTrace | RunTrace


@dataclass
class TraceFile:
    runs: dict[str, list[Line]] = field(default_factory=dict)  # in file order; the last one written is last
    no_run: int = 0  # model calls outside a planner run (chat, drafts, older lines)
    damaged: list[int] = field(default_factory=list)  # line numbers


def _parse(text: str) -> Line:
    value = json.loads(text)
    if not isinstance(value, dict):  # valid JSON, but not a trace line
        raise ValueError("not a trace line")
    if "event" in value:
        return _EVENT.validate_python(value)
    status = Status(value.pop("status"))
    error = value.pop("error", None)
    return ModelCall(TraceMeta.model_validate(value), status, ErrorCode(error) if error else None)


def read_trace(path: Path) -> TraceFile:
    found = TraceFile()
    with path.open(encoding="utf-8") as source:
        for number, text in enumerate(source, 1):
            if not text.strip():
                continue
            try:
                line = _parse(text)
            except (ValueError, TypeError, KeyError):  # pydantic's ValidationError is a ValueError
                found.damaged.append(number)
                continue
            run_id = line.trace.run_id if isinstance(line, ModelCall) else line.run_id
            if run_id is None:
                found.no_run += 1
                continue
            found.runs[run_id] = [*found.runs.pop(run_id, []), line]  # re-inserted, so the latest run is last
    return found


def _clock(at: datetime) -> str:
    return at.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%SZ")


def _detail(label: str, values: TraceDetail) -> str:
    parts = [f"{k}={','.join(v) or '-' if isinstance(v, list) else v}" for k, v in values.items()]
    return f"  {label}: {' '.join(parts)}" if parts else ""


def _chosen(lines: list[Line], at: int) -> str:
    """The step the planner's model call at ``at`` led to: the next tool line, before any other decision."""
    for later in lines[at + 1 :]:
        if isinstance(later, ToolTrace):
            return f"  -> chose {later.tool}"
        if not isinstance(later, ModelCall) or later.trace.capability == "plan-event":
            break
    return "  -> no step"


def _model(lines: list[Line], at: int, call: ModelCall) -> str:
    t = call.trace
    how = "ok" if call.status is Status.OK else f"FAILED ({call.error.value if call.error else 'unknown'})"
    text = (
        f"model    {t.capability} {t.prompt_version or '-'} {t.model or '-'}  {how}  {t.latency_ms} ms  "
        f"{t.tokens_in} in/{t.tokens_out} out  ${t.cost_usd}"
        + (f"  {t.retries} retries" if t.retries else "")
        + ("  replayed" if t.replayed else "")
    )
    decides = t.capability == "plan-event" and call.status is Status.OK
    return text + (_chosen(lines, at) if decides else "")


def _line(lines: list[Line], at: int, line: Line) -> str:
    match line:
        case ModelCall():
            return f"{_clock(line.trace.started_at)}    {_model(lines, at, line)}"
        case RequestTrace():
            return (
                f"{_clock(line.at)}  request  {line.kind}  event revision {line.spec_revision}  "
                f"{line.input_chars} characters of input"
            )
        case ToolTrace():
            why = " ".join(x for x in (line.reason, line.error.value if line.error else None) if x)
            times = [f"{k} {v} ms" for k, v in (("model", line.model_ms), ("tool", line.tool_ms)) if v is not None]
            return (
                f"{_clock(line.at)}    step {line.step:<2} {line.tool}  {line.outcome.value.upper()}"
                + (f" ({why})" if why else "")
                + (f"  [{', '.join(times)}]" if times else "")
                + _detail("args", line.args)
                + _detail("result", line.result)
            )
        case RunTrace():
            plan = f"plan for revision {line.plan_revision}" if line.plan_revision else "no plan"
            return (
                f"{_clock(line.at)}  state    {line.status.value.upper()}"
                + (f" ({line.reason})" if line.reason else "")
                + f"  event revision {line.spec_revision}, {plan}  {line.steps} steps ({line.failed_steps} failed)  "
                f"{line.tasks} tasks  rules: {line.rules_applying} apply, {line.rules_uncertain} unsure  "
                f"cost ${line.cost_usd}" + (f"  {line.latency_ms} ms" if line.latency_ms is not None else "")
            )


def render(run_id: str, lines: list[Line]) -> list[str]:
    calls = [x for x in lines if isinstance(x, ModelCall)]
    states = [x for x in lines if isinstance(x, RunTrace)]
    out = [f"Run {run_id}"]
    out += [_line(lines, at, line) for at, line in enumerate(lines)]
    if lines and isinstance(lines[-1], RunTrace):
        final = lines[-1].status.value
    else:
        final = "unknown: no closing state line (still running, or the process stopped)"
    closed = sum(state.reason != "event-changed" for state in states)  # the API correction closes no new request
    out.append(
        f"Final state: {final}. {closed} request(s) closed, {len(calls)} model call(s), "
        f"{sum(c.status is Status.FAILED for c in calls)} failed, "
        f"{sum(isinstance(x, ToolTrace) for x in lines)} step(s)."
    )
    return out
