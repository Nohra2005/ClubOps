"""Club identity images: authenticated, bounded raster uploads, independent of AI/knowledge ingestion."""

from __future__ import annotations

import hashlib
import io
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

from clubops.api.security import Member

MAX_BYTES = 2 * 1024 * 1024
MAX_SIDE = 4096
MAX_PIXELS = 8_000_000


def clean_image(raw: bytes) -> tuple[bytes, int, int]:
    """Decode actual file contents, then strip metadata and active/trailing content by PNG re-encoding."""
    if not raw or len(raw) > MAX_BYTES:
        raise HTTPException(422, "Choose a PNG, JPEG or WebP image under 2 MB.")
    try:
        with Image.open(io.BytesIO(raw), formats=["PNG", "JPEG", "WEBP"]) as image:
            width, height = image.size
            if max(width, height) > MAX_SIDE or width * height > MAX_PIXELS:
                raise HTTPException(422, "Choose an image up to 4096 pixels per side and 8 megapixels.")
            if getattr(image, "n_frames", 1) != 1:
                raise HTTPException(422, "Choose a still image for your club logo.")
            image.load()  # truncated images fail before anything is stored
            oriented = ImageOps.exif_transpose(image)
            # A fresh image preserves the pixels/alpha, without copying EXIF, text or ICC payloads.
            pixels = oriented.convert("RGBA")
            clean = Image.new("RGBA", pixels.size)
            clean.paste(pixels)
            output = io.BytesIO()
            clean.save(output, format="PNG")
            return output.getvalue(), clean.width, clean.height
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, "This image could not be opened. Choose a valid PNG, JPEG or WebP.") from exc


class LogoStore:
    """One current image per club; transactions make replacement/removal atomic across workers."""

    def __init__(self, data_dir: Path) -> None:
        data_dir.mkdir(parents=True, exist_ok=True)
        self.path = data_dir / "club-logos.db"
        with self.connect() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS logos "
                "(club TEXT PRIMARY KEY, revision TEXT NOT NULL, image BLOB NOT NULL, "
                "width INTEGER NOT NULL, height INTEGER NOT NULL)"
            )

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path)
        try:
            with db:
                yield db
        finally:
            db.close()

    def get(self, club_id: str) -> tuple[str, bytes, int, int] | None:
        with self.connect() as db:
            row = db.execute("SELECT revision, image, width, height FROM logos WHERE club = ?", (club_id,)).fetchone()
        return (str(row[0]), bytes(row[1]), int(row[2]), int(row[3])) if row else None

    def view(self, club_id: str) -> dict[str, Any] | None:
        row = self.get(club_id)
        if row is None:
            return None
        revision, _, width, height = row
        return {"url": f"/api/club/logo/{revision}", "revision": revision, "width": width, "height": height}

    def save(self, club_id: str, raw: bytes) -> dict[str, Any]:
        image, width, height = clean_image(raw)
        revision = hashlib.sha256(image).hexdigest()
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO logos VALUES (?, ?, ?, ?, ?)", (club_id, revision, image, width, height))
        return {"url": f"/api/club/logo/{revision}", "revision": revision, "width": width, "height": height}

    def remove(self, club_id: str) -> None:
        with self.connect() as db:
            db.execute("DELETE FROM logos WHERE club = ?", (club_id,))


def logo_router(store: LogoStore, signed_in: Callable[..., Member], president: Callable[..., Member]) -> APIRouter:
    router = APIRouter(prefix="/api/club/logo", tags=["Club identity"])

    @router.get("")
    def identity(member: Member = Depends(signed_in)) -> dict[str, Any]:  # noqa: B008
        return {"club_id": member.club_id, "logo": store.view(member.club_id)}

    @router.post("")
    async def upload(file: UploadFile, member: Member = Depends(president)) -> dict[str, Any]:  # noqa: B008
        try:
            raw = await file.read(MAX_BYTES + 1)
        finally:
            await file.close()
        return {"club_id": member.club_id, "logo": store.save(member.club_id, raw)}

    @router.delete("")
    def remove(member: Member = Depends(president)) -> dict[str, Any]:  # noqa: B008
        store.remove(member.club_id)
        return {"club_id": member.club_id, "logo": None}

    @router.get("/{revision}")
    def image(revision: str, member: Member = Depends(signed_in)) -> Response:  # noqa: B008
        row = store.get(member.club_id)
        if row is None or row[0] != revision:
            raise HTTPException(404, "This club logo is no longer available.")
        return Response(
            row[1],
            media_type="image/png",
            headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
        )

    return router
