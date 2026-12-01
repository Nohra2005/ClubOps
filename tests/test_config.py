"""Central configuration: safe defaults, environment beats .env, the key stays secret."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from clubops.config import ModelMode, load_settings


def test_defaults_never_call_the_network(tmp_path: Path) -> None:
    settings = load_settings(env={}, dotenv=tmp_path / "missing.env")
    assert settings.mode is ModelMode.REPLAY
    assert settings.calls_network is False
    assert settings.api_key is None
    assert settings.budget_usd_per_packet == Decimal("0.05")
    assert settings.max_steps_per_plan == 60


def test_environment_overrides_dotenv_and_key_is_secret(tmp_path: Path) -> None:
    dotenv = tmp_path / ".env"
    dotenv.write_text(
        "# comment\nCLUBOPS_MODEL=from-dotenv\nCLUBOPS_API_KEY='sk-test'\n"
        "CLUBOPS_BASE_URL=https://example.test/v1/\nnot a pair\n"
    )
    settings = load_settings(env={"CLUBOPS_MODEL": "from-env", "CLUBOPS_MODEL_MODE": "record"}, dotenv=dotenv)
    assert settings.model == "from-env"
    assert settings.base_url == "https://example.test/v1"
    assert settings.mode is ModelMode.RECORD and settings.calls_network
    assert settings.api_key is not None and settings.api_key.get_secret_value() == "sk-test"
    assert "sk-test" not in repr(settings)


def test_a_plan_run_is_limited_by_cost_not_by_eight_steps(tmp_path: Path) -> None:
    from clubops.capabilities.runner import CapabilityError, Usage

    budget = load_settings(env={}, dotenv=tmp_path / "missing.env").new_budget()
    for _ in range(20):  # far more than the old eight calls
        budget.check()
        budget.charge(Usage(cost_usd=Decimal("0.001")))
    budget.charge(Usage(cost_usd=Decimal("0.05")))
    with pytest.raises(CapabilityError, match="cost limit"):
        budget.check()
