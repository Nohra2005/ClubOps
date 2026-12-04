"""C-13 browser fixture: a real HTTP/SQLite app with a scripted model and temporary synthetic data.

Only launched explicitly by web/playwright.live.config.ts. Never included in the deployment image.
"""

import sqlite3
import tempfile
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from scripts.load_rulebook import load

from clubops.api.app import ApiConfig, create_app
from clubops.api.security import MemberStore
from clubops.api.setup import QUESTIONS
from clubops.capabilities.runner import Usage
from clubops.config import ModelMode, load_settings
from clubops.contracts.common import Role
from clubops.documents import DocumentLibrary
from clubops.gmail_connect import GmailSettings
from clubops.learning.capture import ExtractedFact, Extraction, FlatDetails
from clubops.model.budget import Budget
from clubops.model.client import ModelClient
from tests.test_api import NOW, PLAN, Scripts

HANDOVER_ANSWER = "The synthetic receipts are kept in the blue folder."
ADMIN_EMAIL = "admin@example.com"


class ScriptedHandover(ModelClient):
    """One scripted fact for the handover browser test; every other prompt stays replay (never the network)."""

    def __init__(self) -> None:
        super().__init__(replace(load_settings(), mode=ModelMode.REPLAY))

    def complete(self, request: Any, output: Any, budget: Budget | None = None) -> Any:
        if output is Extraction and HANDOVER_ANSWER in request.user:
            fact = ExtractedFact(
                kind="gotcha",
                title="Where receipts are kept",
                statement=HANDOVER_ANSWER,
                quote=HANDOVER_ANSWER,
                source=0,
                details=FlatDetails(trigger="filing", consequence="receipts are lost", avoid_by="using the folder"),
                lasting="lasting",
                stated_as="fact",
            )
            return Extraction(facts=[fact]), Usage(model="scripted", prompt_version=request.prompt_version)
        return super().complete(request, output, budget)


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
    # One club per browser project: a handover is saved per officer.
    for browser in ("desktop", "phone"):
        club = f"handover-{browser}"
        members.add(club, "Synthetic Handover President", f"{club}@example.com", Role.PRESIDENT)
        members.add(club, "Synthetic First Treasurer", f"{club}-first@example.com", Role.TREASURER)
        members.add(club, "Synthetic Second Treasurer", f"{club}-second@example.com", Role.TREASURER)
        # J-38: one club per browser project for the admin to rename, archive and restore (admin-live.spec.ts)
        club = f"admin-club-{browser}"
        members.add(club, "Synthetic Admin Club President", f"{club}@example.com", Role.PRESIDENT)
        members.add(club, "Synthetic Admin Club Treasurer", f"{club}-treasurer@example.com", Role.TREASURER)
        _setup_done(data_dir, club)
    members.close()
    handover = ScriptedHandover()
    scripts = Scripts()
    scripts.queue = [PLAN for _ in range(256)]
    return create_app(
        ApiConfig(
            data_dir,
            "synthetic-browser-secret",
            dev_login=True,
            cookie_secure=False,
            gmail=GmailSettings(operators=frozenset({ADMIN_EMAIL})),  # J-38: the synthetic platform admin
        ),
        scripts.factory(),
        clock=lambda: NOW,
        model_client=lambda: handover,
    )
