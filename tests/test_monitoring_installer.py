"""Proxy application must work without Caddy's optional admin endpoint."""

import runpy
from pathlib import Path
from unittest.mock import Mock

import pytest


def test_proxy_reload_uses_restart_only_when_reload_is_unavailable() -> None:
    module = runpy.run_path(str(Path(__file__).resolve().parents[1] / "web/observability/live/install.py"))
    reload = module["reload_proxy"]
    execute = Mock()
    reload.__globals__["command"] = execute
    dc = ["docker", "compose", "-p", "clubops-prod"]
    reload(dc)
    assert execute.call_count == 1
    execute.reset_mock()
    execute.side_effect = [RuntimeError("admin unavailable"), ""]
    reload(dc)
    assert execute.call_args.args == (*dc, "restart", "https")
    execute.side_effect = RuntimeError("restart failed")
    with pytest.raises(RuntimeError, match="restart failed"):
        reload(dc)
