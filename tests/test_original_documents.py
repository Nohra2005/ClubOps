"""Original files survive extraction errors and remain isolated by club."""

from __future__ import annotations

import base64
import hashlib
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from clubops.api.app import ApiConfig, create_app
from clubops.api.security import MemberStore
from clubops.api.store import ApiStore, UploadRecord
from clubops.contracts.common import Role
from clubops.documents import MAX_FILE, DocumentLibrary
from clubops.gmail_connect import GmailConnectError, GmailService, GmailSettings
from tests import test_api, test_learning
from tests.factories import item, source
from tests.test_api import HEADERS, NOW
from tests.test_gmail_connect import FakeGoogle
from tests.test_inbox_routes import FORWARDER, OSA, _fetch, _mail
from tests.test_learning import Provider

app_client = test_learning.app_client

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aGxkAAAAASUVORK5CYII=")


def test_original_survives_failed_extraction_and_restart(
    app_client: tuple[TestClient, Provider], tmp_path: Path
) -> None:
    client, _ = app_client
    data = b"synthetic unreadable PDF"
    response = client.post("/api/documents", files={"file": ("../policy.pdf", data)}, headers=HEADERS)
    assert response.status_code == 422
    row = client.get("/api/knowledge?tab=documents").json()[0]
    assert row["title"] == "policy.pdf" and row["file_status"] == "unsupported"
    assert row["sha256"] == hashlib.sha256(data).hexdigest()
    assert client.post(f"/api/documents/{row['item_id']}/extract", headers=HEADERS).status_code == 422
    with TestClient(create_app(ApiConfig(tmp_path, "t", dev_login=True, cookie_secure=False))) as restarted:
        restarted.post("/api/auth/dev", json={"email": "tp01@mail.aub.edu"}, headers=HEADERS)
        downloaded = restarted.get(row["download_url"])
        assert downloaded.status_code == 200 and downloaded.content == data
        assert downloaded.headers["x-content-type-options"] == "nosniff"
        assert downloaded.headers["cache-control"] == "private, no-store"
        assert downloaded.headers["content-disposition"].startswith("attachment;")


def test_a_model_failure_leaves_the_original_retryable(app_client: tuple[TestClient, Provider]) -> None:
    client, provider = app_client
    provider.answers.extend(["not json"] * 10)
    response = client.post("/api/documents", files={"file": ("policy.txt", b"Synthetic policy text")}, headers=HEADERS)
    assert response.status_code == 502
    row = client.get("/api/knowledge?tab=documents").json()[0]
    assert row["file_status"] == "failed"
    provider.answers.clear()
    retried = client.post(f"/api/documents/{row['item_id']}/extract", headers=HEADERS)
    assert retried.status_code == 200
    assert client.get("/api/knowledge?tab=documents").json()[0]["file_status"] == "ready"


def test_download_and_logo_are_club_scoped_and_require_approval_to_set(
    app_client: tuple[TestClient, Provider], tmp_path: Path
) -> None:
    client, provider = app_client
    uploaded = client.post("/api/documents", files={"file": ("logo.png", PNG)}, headers=HEADERS).json()
    doc_id = uploaded["item_id"]
    assert provider.prompts == []
    assert client.get("/api/club/logo").json()["logo"] is None
    selected = client.post(f"/api/documents/{doc_id}/logo", headers=HEADERS)
    assert selected.status_code == 200
    logo = selected.json()["logo"]  # the retained image is now the club's one shared logo (C-56)
    assert client.get("/api/club/logo").json()["logo"] == logo
    assert client.get(logo["url"]).headers["content-type"] == "image/png"
    assert client.get(uploaded["download_url"]).content == PNG  # the original stays as uploaded

    client.post("/api/auth/dev", json={"email": "ta03@aub.edu.lb"}, headers=HEADERS)
    assert client.post(f"/api/documents/{doc_id}/logo", headers=HEADERS).status_code == 403
    assert client.post(f"/api/documents/{doc_id}/extract", headers=HEADERS).status_code == 403
    members = MemberStore(tmp_path)
    members.add("other-club", "Synthetic Officer", "officer@example.test", Role.PRESIDENT)
    members.close()
    client.post("/api/auth/dev", json={"email": "officer@example.test"}, headers=HEADERS)
    assert client.get(uploaded["download_url"]).status_code == 404
    assert client.get(logo["url"]).status_code == 404
    assert client.get("/api/club/logo").json()["logo"] is None
    assert client.post(f"/api/documents/{doc_id}/logo", headers=HEADERS).status_code == 404
    client.cookies.clear()
    assert client.get(uploaded["download_url"]).status_code == 401


def test_same_name_files_have_distinct_versions_and_reading_does_not_repeat(
    app_client: tuple[TestClient, Provider],
    tmp_path: Path,
) -> None:
    client, provider = app_client
    provider.answers.extend([{"facts": []}, {"facts": []}])
    first = client.post(
        "/api/documents", files={"file": ("policy.txt", b"First synthetic text")}, headers=HEADERS
    ).json()
    second = client.post(
        "/api/documents", files={"file": ("policy.txt", b"Second synthetic text")}, headers=HEADERS
    ).json()
    assert first["item_id"] != second["item_id"] and first["sha256"] != second["sha256"]
    calls = len(provider.prompts)
    repeated = client.post(f"/api/documents/{first['item_id']}/extract", headers=HEADERS)
    assert repeated.status_code == 200 and len(provider.prompts) == calls
    assert client.get(first["download_url"]).content == b"First synthetic text"
    fact = item("kh-exact-source", sources=[source(f"upload/{first['item_id']}#1")])
    test_api._approve(client, tmp_path, fact)
    documents = {row["item_id"]: row for row in client.get("/api/knowledge?tab=documents").json()}
    assert documents[first["item_id"]]["learned"] == [{"item_id": fact.item_id, "title": fact.title}]
    assert documents[second["item_id"]]["learned"] == []
    assert client.get(f"/api/knowledge/{fact.item_id}").json()["sources"][0]["original_id"] == first["item_id"]


def test_previously_accepted_mail_gets_its_originals_on_the_next_fetch(tmp_path: Path) -> None:
    mail = BytesParser(policy=policy.default).parsebytes(_mail("running-club", "Older accepted source"))
    mail.add_attachment(b"Synthetic old attachment", maintype="application", subtype="pdf", filename="old.pdf")
    google = FakeGoogle()
    google.mails = {"older": mail.as_bytes()}
    assert _fetch(tmp_path, google.mails)["queued"] == 1
    settings = GmailSettings(
        client_id="synthetic-client",
        client_secret="synthetic-secret",  # noqa: S106 - synthetic fixture
        refresh_token="host-refresh",  # noqa: S106
        osa_senders=frozenset({OSA}),
        extra_senders={"running-club": {FORWARDER}},
    )
    assert GmailService(tmp_path, settings, transport=google.transport()).fetch(NOW)["queued"] == 0
    [record] = DocumentLibrary(tmp_path, "running-club").records()
    assert record["name"] == "old.pdf" and record["status"] == "saved"


def test_attachment_retry_preserves_bytes_without_duplicate_records(tmp_path: Path) -> None:
    mail = EmailMessage()
    mail.set_content("Synthetic checked email")
    mail.add_attachment(b"Synthetic original", maintype="application", subtype="pdf", filename="policy.pdf")
    mail.add_attachment(PNG, maintype="image", subtype="png", filename="logo.png", disposition="inline", cid="logo")
    library = DocumentLibrary(tmp_path, "synthetic-club")
    library.attachments(mail.as_bytes(), "synthetic-mail-id", NOW)
    DocumentLibrary(tmp_path, "synthetic-club").attachments(mail.as_bytes(), "synthetic-mail-id", NOW)
    records = library.records()
    assert len(records) == 2 and {r["status"] for r in records} == {"saved"}
    assert {library.content(r["id"])[0] for r in records} == {b"Synthetic original", PNG}  # type: ignore[index]
    assert library.logo() is None  # signature images never silently change the club's logo


def test_checked_mail_retains_attachments_but_refused_mail_does_not(tmp_path: Path) -> None:
    google = FakeGoogle()
    good = BytesParser(policy=policy.default).parsebytes(_mail("running-club", "Synthetic source"))
    good.add_attachment(b"Synthetic source bytes", maintype="application", subtype="pdf", filename="source.pdf")
    good.add_attachment(PNG, maintype="image", subtype="png", cid="synthetic-logo", disposition="inline")
    bad = BytesParser(policy=policy.default).parsebytes(
        _mail("running-club", "Unlisted", original="other@example.test")
    )
    bad.add_attachment(b"Unverified", maintype="application", subtype="pdf", filename="unverified.pdf")
    google.mails = {"good": good.as_bytes(), "bad": bad.as_bytes()}
    settings = GmailSettings(
        client_id="synthetic-client",
        client_secret="synthetic-secret",  # noqa: S106 - synthetic fixture
        refresh_token="host-refresh",  # noqa: S106 - synthetic fixture
        osa_senders=frozenset({OSA}),
        extra_senders={"running-club": {FORWARDER}},
    )
    service = GmailService(tmp_path, settings, transport=google.transport())
    assert service.fetch(NOW)["queued"] == 1
    library = DocumentLibrary(tmp_path, "running-club")
    assert {r["name"] for r in library.records()} == {"source.pdf", "inline-3.png"}
    assert GmailService(tmp_path, settings, transport=google.transport()).fetch(NOW)["queued"] == 0
    assert len(library.records()) == 2


def test_sqlite_backup_restores_original_bytes_and_metadata(tmp_path: Path) -> None:
    library = DocumentLibrary(tmp_path / "live", "synthetic-club")
    doc_id = library.save("source.pdf", b"Synthetic PDF bytes", NOW, "Synthetic Officer")
    restored = DocumentLibrary(tmp_path / "restored", "synthetic-club")
    with sqlite3.connect(library.path) as source, sqlite3.connect(restored.path) as target:
        source.backup(target)
    assert restored.records() == library.records()
    assert restored.content(doc_id) == library.content(doc_id)


def test_legacy_record_is_honest_about_missing_original(
    app_client: tuple[TestClient, Provider], tmp_path: Path
) -> None:
    client, _ = app_client
    store = ApiStore(tmp_path, "running-club")
    store.add_document(UploadRecord("doc-legacy", "old.pdf", NOW.isoformat(), "Synthetic Officer", 0))
    store.close()
    [record] = client.get("/api/knowledge?tab=documents").json()
    assert record["file_status"] == "legacy" and "not retained" in record["note"]
    assert not record.get("download_url")
    assert client.get("/api/documents/doc-legacy/download").status_code == 404


def test_oversized_attachment_has_an_unavailable_record_with_real_size_and_hash(tmp_path: Path) -> None:
    data = b"x" * (MAX_FILE + 1)
    mail = EmailMessage()
    mail.set_content("Synthetic checked email")
    mail.add_attachment(data, maintype="application", subtype="pdf", filename="large.pdf")
    library = DocumentLibrary(tmp_path, "synthetic-club")
    library.attachments(mail.as_bytes(), "synthetic-large", NOW)
    [record] = library.records()
    assert record["status"] == "unavailable" and record["size"] == len(data)
    assert record["sha256"] == hashlib.sha256(data).hexdigest()
    saved = library.content(record["id"])
    assert saved is not None and saved[0] == b""


def test_extraction_lock_can_recover_after_an_interrupted_process(tmp_path: Path) -> None:
    library = DocumentLibrary(tmp_path, "synthetic-club")
    doc_id = library.save("policy.txt", b"Synthetic", NOW, "Synthetic Officer")
    assert library.start_extraction(doc_id)
    assert not library.start_extraction(doc_id)
    library.progress(doc_id, 3, 2)
    with sqlite3.connect(library.path) as db:
        db.execute("UPDATE files SET started_at=0 WHERE id=?", (doc_id,))
    assert library.records()[0]["status"] == "failed"
    assert DocumentLibrary(tmp_path, "synthetic-club").start_extraction(doc_id)
    assert library.records()[0]["processed"] == 3 and library.records()[0]["facts"] == 2


def test_concurrent_first_loads_share_one_valid_library(tmp_path: Path) -> None:
    def save(number: int) -> str:
        library = DocumentLibrary(tmp_path, "synthetic-club")
        return library.save(f"source-{number}.txt", b"Synthetic source", NOW, "Synthetic Officer")

    with ThreadPoolExecutor(max_workers=4) as workers:
        ids = list(workers.map(save, range(8)))
    assert len(set(ids)) == len(DocumentLibrary(tmp_path, "synthetic-club").records()) == 8


def test_attachment_storage_failure_is_actionable_and_fetch_can_resume(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    google = FakeGoogle()
    mail = BytesParser(policy=policy.default).parsebytes(_mail("running-club", "Source"))
    mail.add_attachment(b"Synthetic source", maintype="application", subtype="pdf", filename="source.pdf")
    google.mails = {"source": mail.as_bytes()}
    settings = GmailSettings(
        client_id="synthetic-client",
        client_secret="synthetic-secret",  # noqa: S106 - synthetic fixture
        refresh_token="host-refresh",  # noqa: S106 - synthetic fixture
        osa_senders=frozenset({OSA}),
        extra_senders={"running-club": {FORWARDER}},
    )
    service = GmailService(tmp_path, settings, transport=google.transport())

    def fail(*args: object) -> None:
        raise OSError("synthetic private path")

    with monkeypatch.context() as patch:
        patch.setattr(DocumentLibrary, "attachments", fail)
        with pytest.raises(GmailConnectError, match="check host storage and permissions") as error:
            service.fetch(NOW)
        assert "private path" not in str(error.value)
    assert service.fetch(NOW)["queued"] == 1
    assert len(DocumentLibrary(tmp_path, "running-club").records()) == 1
