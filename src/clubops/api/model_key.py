"""A model provider key pasted in the app (C-75).

The host sets ``CLUBOPS_API_KEY`` in its settings. A president can paste their own OpenRouter key in
Settings instead, for example when the host key runs out: from then on every AI call in this ClubOps
server uses the pasted key, until someone removes it and the host key applies again. The key is checked
with the provider before it is saved, stored encrypted (the same Fernet key as the Google tokens) and
never returned; the app shows only its last four characters.
"""

from __future__ import annotations

import base64
import sqlite3
import threading
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, SecretStr

from clubops.api.security import Member
from clubops.config import Settings

FILE = "model-key.db"
CHECK_SECONDS = 15


def fernet_key(session_secret: str) -> bytes:
    """The key that locks the stored model key, derived from the session secret (a new secret means pasting the
    model key again, nothing else)."""
    derived = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"clubops-model-key").derive(
        (session_secret or "dev-only-secret").encode()
    )
    return base64.urlsafe_b64encode(derived)


@dataclass(frozen=True)
class SavedKey:
    key: SecretStr
    last4: str
    set_by: str
    set_at: str


class ModelKeyStore:
    """One row: the pasted key, encrypted. Reads are cached in memory; the API server is one worker."""

    def __init__(self, data_dir: Path, fernet_key: bytes) -> None:
        data_dir.mkdir(parents=True, exist_ok=True)
        self.path = data_dir / FILE
        self._fernet = Fernet(fernet_key)
        self._lock = threading.Lock()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS model_key (id INTEGER PRIMARY KEY CHECK (id = 1), token BLOB NOT NULL, "
                "last4 TEXT NOT NULL, set_by TEXT NOT NULL, set_at TEXT NOT NULL)"
            )
        self._cached: SavedKey | None = self._read()

    def _read(self) -> SavedKey | None:
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT token, last4, set_by, set_at FROM model_key WHERE id = 1").fetchone()
        if row is None:
            return None
        try:
            key = self._fernet.decrypt(row[0]).decode()
        except InvalidToken:  # the session secret or token key changed: the key must be pasted again
            return None
        return SavedKey(SecretStr(key), str(row[1]), str(row[2]), str(row[3]))

    def get(self) -> SavedKey | None:
        return self._cached

    def save(self, key: str, set_by: str, now: datetime) -> SavedKey:
        saved = SavedKey(SecretStr(key), key[-4:], set_by, now.isoformat(timespec="seconds"))
        with self._lock, closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "INSERT OR REPLACE INTO model_key VALUES (1, ?, ?, ?, ?)",
                (self._fernet.encrypt(key.encode()), saved.last4, saved.set_by, saved.set_at),
            )
            self._cached = saved
        return saved

    def clear(self) -> None:
        with self._lock, closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DELETE FROM model_key")
            self._cached = None

    def apply(self, settings: Settings) -> Settings:
        """The settings with the pasted key in place of the host key, when one is saved."""
        saved = self._cached
        return replace(settings, api_key=saved.key) if saved else settings


class KeyBody(BaseModel):
    key: str = Field(min_length=20, max_length=300)


def check_key(base_url: str | None, key: str, transport: httpx.BaseTransport | None = None) -> dict[str, Any]:
    """Ask the provider whether the key works, before saving it. OpenRouter answers ``GET /key`` with the key's
    limit and usage; any 401/403 means the key is wrong. Returns the credit figures it reported, if any."""
    if not base_url:
        raise HTTPException(409, "This server has no AI provider set up, so a key would not be used.")
    try:
        with httpx.Client(transport=transport, timeout=CHECK_SECONDS) as http:
            response = http.get(f"{base_url}/key", headers={"Authorization": f"Bearer {key}"})
    except httpx.HTTPError:
        raise HTTPException(502, "Could not reach the AI provider to check the key. Try again.") from None
    if response.status_code in (401, 403):
        raise HTTPException(422, "OpenRouter did not accept this key. Copy it again from openrouter.ai/keys.")
    if response.status_code >= 400:
        raise HTTPException(502, f"The AI provider answered {response.status_code} when checking the key.")
    try:
        data = response.json().get("data") or {}
    except ValueError:
        data = {}
    return {"limit": data.get("limit"), "usage": data.get("usage")}


def model_key_router(
    store: ModelKeyStore,
    settings: Callable[[], Settings],
    signed_in: Callable[..., Member],
    president: Callable[..., Member],
    *,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    transport: httpx.BaseTransport | None = None,
) -> APIRouter:
    router = APIRouter(prefix="/api/model-key", tags=["AI provider key"])

    def view() -> dict[str, Any]:
        saved = store.get()
        host = settings().api_key is not None
        if saved:
            return {"source": "app", "last4": saved.last4, "set_by": saved.set_by, "set_at": saved.set_at}
        return {"source": "host" if host else "none", "last4": None, "set_by": None, "set_at": None}

    @router.get("")
    def current(member: Member = Depends(signed_in)) -> dict[str, Any]:  # noqa: B008
        return view()

    @router.post("")
    def save(body: KeyBody, member: Member = Depends(president)) -> dict[str, Any]:  # noqa: B008
        key = body.key.strip()
        if any(c.isspace() for c in key):
            raise HTTPException(422, "A key has no spaces. Copy it again from openrouter.ai/keys.")
        credit = check_key(settings().base_url, key, transport)
        store.save(key, member.name, clock())
        return {**view(), "credit": credit}

    @router.delete("")
    def remove(member: Member = Depends(president)) -> dict[str, Any]:  # noqa: B008
        store.clear()
        return view()

    return router
