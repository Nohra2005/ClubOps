"""C-13 browser fixture: a real HTTP/SQLite app with a scripted model and temporary synthetic data.

Only launched explicitly by web/playwright.live.config.ts. Never included in the deployment image.
"""

import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from fastapi import FastAPI
from scripts.load_rulebook import load

from clubops.api.app import ApiConfig, create_app
from clubops.api.security import MemberStore
from clubops.api.setup import QUESTIONS
from clubops.contracts.common import Role
from clubops.documents import DocumentLibrary
from tests.test_api import NOW, PLAN, Scripts


def _setup_done(data_dir: Path, club: str) -> None:
    """Mark the club's setup interview finished, so the browser opens its workspace instead of setup."""
    (data_dir / "setup").mkdir(exist_ok=True)
    with closing(sqlite3.connect(data_dir / "setup" / f"{club}.sqlite3")) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS progress (singleton INTEGER PRIMARY KEY CHECK(singleton = 1), "
            "position INTEGER NOT NULL, digest TEXT, pending TEXT)"
        )
        db.execute("INSERT OR REPLACE INTO progress(singleton, position) VALUES (1, ?)", (len(QUESTIONS),))


def build() -> FastAPI:
    output = Path("output")
    output.mkdir(exist_ok=True)
    data_dir = Path(tempfile.mkdtemp(prefix="live-web-api-", dir=output)).resolve()
    load(data_dir, None)
    members = MemberStore(data_dir)
    members.add("running-club", "Synthetic President", "president@example.com", Role.PRESIDENT)
    # Separate empty clubs keep durable setup progress isolated between browser projects.
    for browser in ("desktop", "phone"):
        club = f"setup-{browser}"
        members.add(club, "Synthetic Setup President", f"{club}@example.com", Role.PRESIDENT)
        members.add(club, "Synthetic Setup Adviser", f"{club}-adviser@example.com", Role.ADVISER)
        members.add(
            f"documents-{browser}", "Synthetic Document Officer", f"documents-{browser}@example.com", Role.PRESIDENT
        )
        library = DocumentLibrary(data_dir, f"documents-{browser}")
        original = library.save("synthetic-retry.txt", b" ", NOW, "Synthetic Officer")
        library.finish(original, "failed", 0, "Synthetic interrupted read. Original saved.")
        # C-39: a set-up club whose cabinet turns over (web/e2e/turnover-live.spec.ts).
        club = f"turnover-{browser}"
        members.add(club, "Synthetic Turnover President", f"{club}@example.com", Role.PRESIDENT)
        members.add(club, "Synthetic Outgoing Treasurer", f"{club}-treasurer@example.com", Role.TREASURER)
        members.add(club, "Synthetic Turnover Adviser", f"{club}-adviser@example.com", Role.ADVISER)
        _setup_done(data_dir, club)
    members.close()
    scripts = Scripts()
    scripts.queue = [PLAN for _ in range(256)]
    return create_app(
        ApiConfig(data_dir, "synthetic-browser-secret", dev_login=True, cookie_secure=False),
        scripts.factory(),
        clock=lambda: NOW,
    )
