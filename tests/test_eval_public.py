"""``make eval`` runs offline and gives the numbers the README and eval/README.md quote."""

from __future__ import annotations

from pathlib import Path

import pytest
from scripts.eval_public import main

CHECKLIST = "| checklist | 0.96 | 0.96 | 0.46 | 0.62 | 2 | 52 | 0 | 0 | 0.0000 | 0.0000 | 0 |"
LEARNED = "case-0001,Reserve the synthetic studio with form A.,Reserve the synthetic studio with form A."


def test_the_public_evaluation_gives_the_documented_results(tmp_path: Path, capfd: pytest.CaptureFixture[str]) -> None:
    assert main(["--out", str(tmp_path)]) == 0
    assert CHECKLIST in (tmp_path / "plans.md").read_text(encoding="utf-8")
    assert LEARNED in capfd.readouterr().out
    for page in ("README.md", "eval/README.md"):
        assert "recall 0.96, precision 0.46" in Path(page).read_text(encoding="utf-8"), page


def test_a_missing_recording_fails_the_public_evaluation(tmp_path: Path) -> None:
    assert main(["--out", str(tmp_path), "--recordings", str(tmp_path / "none")]) != 0
