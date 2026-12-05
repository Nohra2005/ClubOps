"""Facts the setup and architecture pages state about the code are checked against the code (F-481)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from scripts.load_rulebook import read_rulebook

from clubops.agent.planner import Tool
from clubops.config import load_settings

CURRENT_PAGES = ("README.md", "docs/architecture.md", "docs/api.md", "docs/plan.md", "eval/README.md")


def text(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


@pytest.mark.parametrize("page", CURRENT_PAGES)
def test_a_page_states_the_real_plan_limits_and_rule_count(page: str, tmp_path: Path) -> None:
    settings = load_settings(env={}, dotenv=tmp_path / "no.env")
    rules = len(read_rulebook())
    body = text(page)
    assert not re.findall(r"\b8[ -]steps?\b|\beight steps\b", body), "the 8-step limit was replaced by D-179"
    for count in re.findall(r"\b(\d+) (?:AUB )?rules\b", body):
        assert int(count) == rules, f"{page} says {count} rules, the rulebook has {rules}"
    for ceiling in re.findall(r"\b(\d+)[ -]steps? (?:as a |only as a )?(?:safety )?ceiling", body):
        assert int(ceiling) == settings.max_steps_per_plan
    assert settings.max_steps_per_plan == 60 and str(settings.budget_usd_per_packet) == "0.05"


def test_the_readme_states_the_real_tool_count_and_make_targets() -> None:
    readme = text("README.md")
    assert f"from {len(Tool)} tools" in readme
    targets = set(re.findall(r"^([a-z-]+):", text("Makefile"), re.MULTILINE))
    named = set(re.findall(r"^make ([a-z-]+)", readme, re.MULTILINE))
    assert named and named <= targets, f"README names make targets that do not exist: {named - targets}"
