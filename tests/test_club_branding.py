"""C-56: real HTTP, cookies and durable club image isolation; synthetic pixels only."""

import io
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, PngImagePlugin

from clubops.api.app import ApiConfig, create_app
from clubops.api.branding import MAX_BYTES, LogoStore
from clubops.api.security import MemberStore
from clubops.contracts.common import Role

HEADERS = {"X-Requested-With": "ClubOps"}


def raster(size: tuple[int, int] = (240, 80), color: str = "#075e77", fmt: str = "PNG") -> bytes:
    out = io.BytesIO()
    image = Image.new("RGBA" if fmt != "JPEG" else "RGB", size, color)
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("Comment", "SYNTHETIC_METADATA_CANARY")
    image.save(out, format=fmt, pnginfo=metadata)
    return out.getvalue()


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    members = MemberStore(tmp_path)
    members.add("logo-one", "Synthetic President", "president@example.com", Role.PRESIDENT)
    members.add("logo-one", "Synthetic Officer", "officer@example.com", Role.EVENTS)
    members.add("logo-two", "Other President", "other@example.com", Role.PRESIDENT)
    members.close()
    config = ApiConfig(tmp_path, "synthetic-logo-secret", dev_login=True, cookie_secure=False)
    with TestClient(create_app(config)) as c:
        yield c


def login(c: TestClient, email: str = "president@example.com") -> None:
    assert c.post("/api/auth/dev", json={"email": email}, headers=HEADERS).status_code == 200


def upload(c: TestClient, raw: bytes) -> dict[str, object]:
    reply = c.post("/api/club/logo", files={"file": ("../../ignored-name.png", raw, "image/png")}, headers=HEADERS)
    assert reply.status_code == 200, reply.text
    return dict(reply.json()["logo"])


def test_logo_replace_persist_read_and_remove(client: TestClient, tmp_path: Path) -> None:
    login(client)
    assert client.get("/api/me").json()["club"]["logo"] is None
    logo = upload(client, raster())
    assert logo["width"] == 240 and logo["height"] == 80
    assert client.get("/api/me").json()["club"]["logo"] == logo
    assert LogoStore(tmp_path).view("logo-one") == logo  # new store/connection, no process-local state
    image = client.get(str(logo["url"]))
    assert image.headers["content-type"] == "image/png"
    assert image.headers["cache-control"] == "private, no-store"
    assert image.headers["x-content-type-options"] == "nosniff"
    assert b"SYNTHETIC_METADATA_CANARY" not in image.content
    with Image.open(io.BytesIO(image.content)) as decoded:
        assert decoded.size == (240, 80)
    assert upload(client, raster()) == logo  # safe repeat after an unconfirmed acknowledgement
    replacement = upload(client, raster(color="#83ebce"))
    assert replacement != logo
    assert client.get(str(logo["url"])).status_code == 404
    assert client.delete("/api/club/logo", headers=HEADERS).json()["logo"] is None
    assert client.delete("/api/club/logo", headers=HEADERS).status_code == 200
    assert LogoStore(tmp_path).view("logo-one") is None
    assert client.get(str(replacement["url"])).status_code == 404


@pytest.mark.parametrize("fmt", ["PNG", "JPEG", "WEBP"])
def test_supported_formats_are_served_as_clean_png(client: TestClient, fmt: str) -> None:
    login(client)
    logo = upload(client, raster(fmt=fmt))
    assert client.get(str(logo["url"])).content.startswith(b"\x89PNG\r\n\x1a\n")


@pytest.mark.parametrize("bad", [b"<svg onload='alert(1)'/>", b"not an image", b"", b"x" * (MAX_BYTES + 1)])
def test_bad_upload_preserves_previous_logo(client: TestClient, bad: bytes) -> None:
    login(client)
    logo = upload(client, raster())
    reply = client.post("/api/club/logo", files={"file": ("looks-safe.png", bad, "image/png")}, headers=HEADERS)
    assert reply.status_code == 422
    assert client.get("/api/club/logo").json()["logo"] == logo


@pytest.mark.parametrize("size", [(4097, 1), (3000, 3000)])
def test_pixel_limits(client: TestClient, size: tuple[int, int]) -> None:
    login(client)
    reply = client.post("/api/club/logo", files={"file": ("large.png", raster(size), "image/png")}, headers=HEADERS)
    assert reply.status_code == 422


def test_animation_is_rejected(client: TestClient) -> None:
    login(client)
    out = io.BytesIO()
    Image.new("RGBA", (10, 10), "red").save(
        out, format="PNG", save_all=True, append_images=[Image.new("RGBA", (10, 10), "blue")]
    )
    assert (
        client.post("/api/club/logo", files={"file": ("moving.png", out.getvalue())}, headers=HEADERS).status_code
        == 422
    )


def test_permissions_csrf_and_club_isolation(client: TestClient) -> None:
    assert client.get("/api/club/logo").status_code == 401
    login(client)
    logo = upload(client, raster())
    assert client.post("/api/club/logo", files={"file": ("logo.png", raster())}).status_code == 403
    assert client.delete("/api/club/logo").status_code == 403
    login(client, "officer@example.com")
    assert client.get(str(logo["url"])).status_code == 200
    assert client.post("/api/club/logo", files={"file": ("logo.png", raster())}, headers=HEADERS).status_code == 403
    assert client.delete("/api/club/logo", headers=HEADERS).status_code == 403
    login(client, "other@example.com")
    assert client.get(str(logo["url"])).status_code == 404
    assert client.get("/api/club/logo").json()["logo"] is None
    upload(client, raster(color="blue"))
    login(client)
    assert client.get("/api/club/logo").json()["logo"] == logo
    client.cookies.clear()
    assert client.get(str(logo["url"])).status_code == 401
