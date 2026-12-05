"""The public part of the evaluation, offline (``make eval``): no key, no network, no private data.

  uv run python scripts/eval_public.py

1. Planning: the keyword checklist baseline on the synthetic events in ``eval/synthetic-events.csv``,
   scored against their labels. The table is printed and written to ``output/eval/plans.md``.
2. Learning: the two synthetic cases in ``tests/fixtures/learning.synthetic.csv``, replayed from the
   hand-made recordings beside them, printed as the review sheet with its rating columns blank.

Neither number measures ClubOps's quality: the checklist is a baseline and the recordings are made up.
The held-out comparison uses private club data (eval/README.md).
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess  # nosec B404 - runs this repo's own scripts
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORDINGS = ROOT / "tests" / "fixtures" / "learning-recordings"


def run(*args: str | Path) -> int:
    """One evaluation script in replay mode, whatever the local ``.env`` says."""
    env = {**os.environ, "CLUBOPS_MODEL_MODE": "replay", "CLUBOPS_API_KEY": "", "PYTHONUTF8": "1"}
    done = subprocess.run([sys.executable, *map(str, args)], cwd=ROOT, env=env, check=False)  # noqa: S603  # nosec B603
    return done.returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=ROOT / "output" / "eval", help="folder for the planning table")
    parser.add_argument("--recordings", type=Path, default=RECORDINGS, help="learning replay recordings")
    args = parser.parse_args(argv)
    out = args.out.resolve()

    print("== Planning: checklist baseline on the 10 synthetic events ==", flush=True)
    planning = run(
        ROOT / "scripts" / "eval_plans.py",
        "--events",
        ROOT / "eval" / "synthetic-events.csv",
        "--systems",
        "checklist",
        "--out",
        out / "plans.md",
    )
    if planning:
        return planning

    print("== Learning: replay of the 2 synthetic cases ==", flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        sheet = Path(tmp) / "learning-review.csv"
        replay = run(
            ROOT / "scripts" / "eval_learning.py",
            "export",
            "--cases",
            ROOT / "tests" / "fixtures" / "learning.synthetic.csv",
            "--as-of",
            "2026-10-29",  # the date the recordings were made for
            "--model",
            "fake-model",
            "--dataset-kind",
            "synthetic",
            "--recordings",
            args.recordings.resolve(),
            "--sheet",
            sheet,
        )
        manifest = sheet.with_suffix(".run.json")
        if not sheet.exists() or not manifest.exists():
            print("Replay failed: no review sheet was written.", file=sys.stderr)
            return replay or 1
        cases = json.loads(manifest.read_text(encoding="utf-8"))["cases"]
        sys.stdout.buffer.write(sheet.read_bytes().removeprefix(b"\xef\xbb\xbf"))
        sys.stdout.flush()
    failed = [f"{case['case']}: {case['error']}" for case in cases if case["error"]]
    if failed or replay:
        print(f"Replay failed: {failed}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
