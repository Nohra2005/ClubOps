"""Private originals. Each club's metadata and bytes commit together in SQLite."""

from __future__ import annotations

import hashlib
import sqlite3
import time
import uuid
from contextlib import closing
from datetime import datetime
from email import policy
from email.parser import BytesParser
from pathlib import Path
from typing import Any

MAX_FILE = 10 * 1024 * 1024
MIME = {
    "pdf": "application/pdf",
    "txt": "text/plain",
    "md": "text/plain",
    "csv": "text/csv",
    "eml": "message/rfc822",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
}


# E-mail keeps documents only. Pictures (signature logos, photos) and signature files are not documents.
PICTURE_EXTENSIONS = frozenset(
    {"png", "jpg", "jpeg", "gif", "webp", "bmp", "tif", "tiff", "svg", "ico", "heic", "heif"}
)
SIGNATURE_TYPES = frozenset(
    {"application/pkcs7-signature", "application/x-pkcs7-signature", "application/pgp-signature"}
)


def is_picture_or_signature(name: str, content_type: str) -> bool:
    """Decided by the file's own type and extension, never by its name or size."""
    extension = name.lower().rsplit(".", 1)[-1] if "." in name else ""
    return (
        content_type.lower().startswith("image/")
        or content_type.lower() in SIGNATURE_TYPES
        or extension in PICTURE_EXTENSIONS
        or extension == "p7s"
    )


def image_type(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    return None


class DocumentLibrary:
    def __init__(self, data_dir: Path, club_id: str) -> None:
        # Calendar/email tags never become filesystem paths.
        root = data_dir / "originals"
        root.mkdir(parents=True, exist_ok=True)
        self.path = root / f"{hashlib.sha256(club_id.encode()).hexdigest()}.db"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS files (id TEXT PRIMARY KEY, name TEXT NOT NULL, mime TEXT NOT NULL, "
                "content BLOB NOT NULL, sha256 TEXT NOT NULL, uploaded_at TEXT NOT NULL, uploaded_by TEXT NOT NULL, "
                "origin TEXT NOT NULL, source_key TEXT UNIQUE, purpose TEXT NOT NULL, "
                "status TEXT NOT NULL, facts INTEGER NOT NULL DEFAULT 0, note TEXT NOT NULL DEFAULT '', "
                "processed INTEGER NOT NULL DEFAULT 0, started_at REAL NOT NULL DEFAULT 0, "
                "original_size INTEGER NOT NULL)"
            )
            db.execute("CREATE TABLE IF NOT EXISTS assets (name TEXT PRIMARY KEY, file_id TEXT NOT NULL)")

    def save(
        self,
        name: str,
        data: bytes,
        now: datetime,
        actor: str,
        *,
        origin: str = "upload",
        source_key: str | None = None,
        purpose: str = "document",
        available: bool = True,
    ) -> str:
        if available and len(data) > MAX_FILE:
            raise ValueError("The original is too large to retain (10 MB maximum).")
        safe_name = name.replace("\\", "/").rsplit("/", 1)[-1]
        safe_name = "".join(c for c in safe_name if c.isprintable())[:120] or "attachment"
        mime = MIME.get(safe_name.lower().rsplit(".", 1)[-1], "application/octet-stream")
        doc_id = f"doc-{uuid.uuid4().hex}"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "INSERT OR IGNORE INTO files "
                "(id, name, mime, content, sha256, uploaded_at, uploaded_by, origin, "
                "source_key, purpose, status, original_size) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    doc_id,
                    safe_name,
                    mime,
                    data if available else b"",
                    hashlib.sha256(data).hexdigest(),
                    now.isoformat(),
                    actor,
                    origin,
                    source_key,
                    purpose,
                    "saved" if available else "unavailable",
                    len(data),
                ),
            )
            if source_key is not None:
                row = db.execute("SELECT id FROM files WHERE source_key=?", (source_key,)).fetchone()
                if row is not None:
                    doc_id = str(row[0])
        return doc_id

    def records(self) -> list[dict[str, Any]]:
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                "SELECT id, name, mime, original_size AS size, sha256, uploaded_at, uploaded_by, "
                "origin, purpose, status, facts, note, processed, started_at FROM files ORDER BY uploaded_at DESC, id"
            ).fetchall()
        records = [dict(row) for row in rows]
        for record in records:
            if record["status"] == "extracting" and record["started_at"] < time.time() - 900:
                record.update(status="failed", note="Reading was interrupted. Retry to continue.")
        return records

    def content(self, doc_id: str) -> tuple[bytes, str, str] | None:
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT content, mime, name FROM files WHERE id=?", (doc_id,)).fetchone()
        return (bytes(row[0]), str(row[1]), str(row[2])) if row else None

    def start_extraction(self, doc_id: str) -> bool:
        with closing(sqlite3.connect(self.path)) as db, db:
            return (
                db.execute(
                    "UPDATE files SET status='extracting', note='', started_at=? WHERE id=? "
                    "AND (status IN ('saved', 'failed') OR (status='extracting' AND started_at < ?))",
                    (time.time(), doc_id, time.time() - 900),
                ).rowcount
                == 1
            )

    def finish(self, doc_id: str, status: str, facts: int, note: str = "") -> None:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE files SET status=?, facts=?, note=? WHERE id=?", (status, facts, note, doc_id))

    def progress(self, doc_id: str, processed: int, facts: int) -> None:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "UPDATE files SET processed=?, facts=?, started_at=? WHERE id=?",
                (processed, facts, time.time(), doc_id),
            )

    def set_logo(self, doc_id: str) -> None:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT OR REPLACE INTO assets VALUES ('logo', ?)", (doc_id,))
            db.execute("UPDATE files SET purpose='logo' WHERE id=?", (doc_id,))

    def logo(self) -> str | None:
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT file_id FROM assets WHERE name='logo'").fetchone()
        return str(row[0]) if row else None

    def drop_email_pictures(self) -> int:
        """Remove pictures an earlier version kept from e-mail (signature logos). Never touches uploads, the club
        logo, or a file facts were read from."""
        with closing(sqlite3.connect(self.path)) as db, db:
            rows = db.execute(
                "SELECT id, name, mime FROM files WHERE origin='email' AND facts=0 "
                "AND id NOT IN (SELECT file_id FROM assets)"
            ).fetchall()
            ids = [row[0] for row in rows if is_picture_or_signature(str(row[1]), str(row[2]))]
            db.executemany("DELETE FROM files WHERE id=?", [(doc_id,) for doc_id in ids])
        return len(ids)

    def attachments(self, raw: bytes, message_id: str, now: datetime) -> None:
        """Retain named MIME parts only after the inbox's sender/club checks. No model calls."""
        mail = BytesParser(policy=policy.default).parsebytes(raw)
        for index, part in enumerate(mail.walk()):
            name = part.get_filename()
            if not name or part.is_multipart() or is_picture_or_signature(name, part.get_content_type()):
                continue
            data = part.get_payload(decode=True)
            if not isinstance(data, bytes):
                continue
            too_large = len(data) > MAX_FILE
            doc_id = self.save(
                name,
                data,
                now,
                "Email attachment",
                origin="email",
                source_key=f"{message_id}/{index}",
                available=not too_large,
            )
            if too_large:
                self.finish(
                    doc_id, "unavailable", 0, "Original exceeds the 10 MB storage limit; upload a smaller file."
                )
