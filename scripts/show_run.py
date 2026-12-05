"""Print one planner run's timeline from a trace file (D-240).

python scripts/show_run.py <trace.jsonl>                  # the run written to last
python scripts/show_run.py <trace.jsonl> --run-id run-... # one run
python scripts/show_run.py <trace.jsonl> --list           # every run id, with its final state

A club's file is <data dir>/reports/<club>/traces.jsonl.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from clubops.reports.timeline import read_trace, render


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print one planner run's timeline from a trace file.")
    parser.add_argument("trace", type=Path)
    parser.add_argument("--run-id", help="default: the run written to last")
    parser.add_argument("--list", action="store_true", help="list the runs in the file")
    args = parser.parse_args(argv)
    if not args.trace.is_file():
        print(f"No such trace file: {args.trace}", file=sys.stderr)
        return 1
    found = read_trace(args.trace)
    if found.damaged:
        print(f"Skipped damaged line(s): {', '.join(map(str, found.damaged[:20]))}", file=sys.stderr)
    if not found.runs:
        print(f"No planner runs in this file ({found.no_run} model call(s) outside a run).", file=sys.stderr)
        return 1
    if args.list:
        for run_id, lines in found.runs.items():
            print(render(run_id, lines)[-1].replace("Final state:", f"{run_id}:"))
        return 0
    run_id = args.run_id or list(found.runs)[-1]
    if run_id not in found.runs:
        print(f"No run {run_id} in this file. Use --list.", file=sys.stderr)
        return 1
    print("\n".join(render(run_id, found.runs[run_id])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
