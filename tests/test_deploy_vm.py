"""scripts/deploy_vm.sh against fake docker/curl/tar: it switches only to a running, healthy new image (F-529)."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path("scripts/deploy_vm.sh").resolve()
SHA = "0123456789abcdef0123456789abcdef01234567"

FAKE_DOCKER = r"""#!/usr/bin/env bash
echo "docker $*" >> "$FAKE/log"
case "$1 $2" in
  "inspect -f")
    case "$3" in *Health*) echo "${FAKE_HEALTH:-healthy}" ;; *) cat "$FAKE/running" ;; esac ;;
  "exec -i") cat > /dev/null; echo "backed up 1 databases" ;;
  "exec "*) echo "synthetic-client-id" ;;
  "compose -p")
    [ -n "${FAKE_STUCK:-}" ] && exit 0
    grep -oE 'clubops:[^"[:space:]]+' "$5" > "$FAKE/running" ;;
esac
exit 0
"""

FAKE_CURL = r"""#!/usr/bin/env bash
echo "curl $*" >> "$FAKE/log"
case "$*" in
  *api.github.com*) echo "{\"status\": \"${FAKE_COMPARE:-behind}\"}" ;;
  *codeload*) echo "tarball" ;;
  *api/me*) printf '%s' "${FAKE_ME:-401}" ;;
esac
"""


def run(tmp_path: Path, image: str = "clubops:2da7823", sha: str = SHA, **env: str) -> tuple[int, str, str]:
    fake = tmp_path / "fake"
    (fake / "bin").mkdir(parents=True)
    for name, body in {"docker": FAKE_DOCKER, "curl": FAKE_CURL, "tar": "#!/bin/sh\ncat > /dev/null\n"}.items():
        p = fake / "bin" / name
        p.write_text(body, newline="\n")
        p.chmod(0o755)
    (fake / "running").write_text(image + "\n")
    (fake / "log").write_text("")
    compose = tmp_path / "compose.yaml"
    compose.write_text(f'{{"services": {{"app": {{"image": "{image}", "restart": "always"}}}}}}\n')
    full_env = {
        **os.environ,
        "PATH": f"{fake / 'bin'}:{os.environ['PATH']}",
        "FAKE": str(fake),
        "CLUBOPS_COMPOSE": str(compose),
        "CLUBOPS_WORK": str(tmp_path),
        "CLUBOPS_DEPLOY_WAIT": "0",
        **env,
    }
    command = ["/usr/bin/env", "bash", str(SCRIPT), sha]
    if os.name == "nt":
        git = shutil.which("git")
        bash = Path(git).parent.parent / "bin" / "bash.exe" if git else None
        if bash is None or not bash.is_file():
            pytest.skip("deployment shell tests require Git Bash on Windows")
        script = tmp_path / SCRIPT.name
        script.write_text(SCRIPT.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
        full_env["PATH"] = os.environ["PATH"]
        command = [
            str(bash),
            "-c",
            'export PATH="$(cygpath -u "$1"):$PATH"; exec bash "$2" "$3"',
            "deploy-test",
            str(fake / "bin"),
            script.as_posix(),
            sha,
        ]
    out = subprocess.run(  # noqa: S603 (fixed repo script, fake tools, synthetic paths)
        command,
        env=full_env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    return out.returncode, out.stdout + out.stderr, compose.read_text()


@pytest.mark.parametrize("live", ["clubops:2da7823", "clubops:latest"])
def test_switches_from_any_live_tag_and_checks_the_running_image(tmp_path: Path, live: str) -> None:
    code, out, compose = run(tmp_path, image=live)
    assert code == 0, out
    assert '"image": "clubops:0123456"' in compose
    assert "4/4 OK: clubops:0123456 running" in out


def test_rolls_back_when_the_old_image_keeps_running(tmp_path: Path) -> None:
    code, out, compose = run(tmp_path, FAKE_STUCK="1")
    assert code == 1
    assert "ROLLBACK: the app runs clubops:2da7823, not clubops:0123456" in out
    assert '"image": "clubops:2da7823"' in compose


def test_rolls_back_when_unhealthy_or_api_me_is_wrong(tmp_path: Path) -> None:
    code, out, compose = run(tmp_path, FAKE_ME="502")
    assert code == 1
    assert "ROLLBACK: health=healthy /api/me=502" in out
    assert '"image": "clubops:2da7823"' in compose


@pytest.mark.parametrize(("sha", "compare"), [("0123456", "behind"), (SHA, "ahead"), (SHA, "diverged")])
def test_refuses_a_short_sha_or_one_not_on_main(tmp_path: Path, sha: str, compare: str) -> None:
    code, out, compose = run(tmp_path, sha=sha, FAKE_COMPARE=compare)
    assert code == 2
    assert "STOP" in out
    assert "docker build" not in (tmp_path / "fake" / "log").read_text()
    assert '"image": "clubops:2da7823"' in compose
