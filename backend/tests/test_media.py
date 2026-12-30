"""Uploading pictures: what comes out is small and says nothing about where it was taken."""

from __future__ import annotations

import io
import struct
import zlib
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.core.config import settings
from app.main import create_app
from app.providers.storage import IMMUTABLE, storage
from tests.conftest import requires_db
from tests.world import World, ok, refused

pytestmark = requires_db

GPS = 0x8825


def _photo(
    size: tuple[int, int] = (3000, 2000), kind: str = "JPEG", colour: str = "#aa5533", **save: Any
) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, colour).save(buffer, kind, **save)
    return buffer.getvalue()


def _upload(person: Any, raw: bytes, kind: str = "image/jpeg") -> Any:
    return person.request("POST", "/media", files={"file": ("photo.jpg", raw, kind)})


def _file(url: str) -> Image.Image:
    return Image.open(Path(settings.local_media_root) / url.rsplit("/", 1)[1])


def test_three_sizes_and_a_colour(world: World) -> None:
    image = ok(_upload(world.person(), _photo()), 201)
    assert (image["width"], image["height"]) == (1280, 853)
    assert image["color"].startswith("#") and len(image["color"]) == 7
    red = int(image["color"][1:3], 16)
    assert abs(red - 0xAA) <= 4
    for name, width in (("w1280", 1280), ("w640", 640), ("w240", 240)):
        assert image[name].startswith("http://testserver/media/")
        answer = world.client.get(image[name].removeprefix("http://testserver"))
        assert answer.status_code == 200 and answer.headers["content-type"] == "image/webp"
        assert "immutable" in answer.headers["cache-control"]
        assert Image.open(io.BytesIO(answer.content)).width == width


def test_location_and_camera_are_gone(world: World) -> None:
    exif = Image.Exif()
    exif[0x010F] = "SecretCameraMaker"
    gps = exif.get_ifd(GPS)
    gps.update({1: "N", 2: (33.0, 30.0, 49.7), 3: "E", 4: (36.0, 16.0, 35.4)})
    raw = _photo(exif=exif.tobytes(), comment=b"home address")
    assert b"SecretCameraMaker" in raw and Image.open(io.BytesIO(raw)).getexif().get_ifd(GPS)
    image = ok(_upload(world.person(), raw), 201)
    for name in ("w1280", "w640", "w240"):
        path = Path(settings.local_media_root) / image[name].rsplit("/", 1)[1]
        content = path.read_bytes()
        assert b"SecretCameraMaker" not in content and b"home address" not in content
        assert b"EXIF" not in content and b"XMP" not in content
        assert not Image.open(path).getexif()


def test_a_sideways_phone_photo_stands_upright(world: World) -> None:
    exif = Image.Exif()
    exif[0x0112] = 6  # taken in portrait, stored lying down
    image = ok(_upload(world.person(), _photo((1200, 800), exif=exif.tobytes())), 201)
    assert (image["width"], image["height"]) == (800, 1200)


def test_small_and_transparent_pictures(world: World) -> None:
    buffer = io.BytesIO()
    Image.new("RGBA", (100, 50), (0, 0, 0, 0)).save(buffer, "PNG")
    image = ok(_upload(world.person(), buffer.getvalue(), "image/png"), 201)
    assert (image["width"], image["height"]) == (100, 50), "never enlarged"
    assert image["color"] == "#ffffff", "white behind transparent parts, not black"
    ok(_upload(world.person(), _photo(kind="WEBP"), "image/webp"), 201)


def _png_claiming(width: int, height: int) -> bytes:
    """A few bytes that say they unpack into a gigantic picture."""

    def chunk(name: bytes, body: bytes) -> bytes:
        return (
            struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name + body))
        )

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(b"\0" * 1000))
        + chunk(b"IEND", b"")
    )


@pytest.mark.parametrize("size", [(6000, 4001), (50_000, 50_000)])
def test_pixel_bombs_are_refused_before_decoding(world: World, size: tuple[int, int]) -> None:
    answer = _upload(world.person(), _png_claiming(*size), "image/png")
    code = answer.json()["error"]["code"]
    assert code in ("VALIDATION_ERROR", "UNSUPPORTED_MEDIA"), answer.text


@pytest.mark.parametrize(
    ("raw", "kind"),
    [
        (b"", "image/jpeg"),
        (b"%PDF-1.7 hello", "image/jpeg"),
        (
            b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>",
            "image/svg+xml",
        ),
        (_photo()[:4000], "image/jpeg"),
        (_photo(), "text/html"),
        (_photo(kind="GIF"), "image/gif"),
        (_photo(kind="GIF"), "image/png"),
    ],
    ids=["empty", "pdf", "svg", "cut-off", "wrong-type", "gif", "gif-as-png"],
)
def test_other_files_are_refused(world: World, raw: bytes, kind: str) -> None:
    refused(_upload(world.person(), raw, kind), "UNSUPPORTED_MEDIA")


def test_big_files_are_refused(world: World) -> None:
    raw = _photo((64, 64)) + b"\0" * (settings.max_upload_size_bytes + 1)
    answer = _upload(world.person(), raw)
    assert answer.status_code == 413
    assert refused(answer, "FILE_TOO_LARGE")["max_mb"] == 10


def test_uploading_needs_an_account(client, clean_tables) -> None:
    answer = client.post("/api/v1/media", files={"file": ("a.jpg", _photo(), "image/jpeg")})
    refused(answer, "UNAUTHORIZED")


def test_only_my_own_pictures(world: World) -> None:
    giver, thief = world.person("ليلى"), world.person("غريب")
    first, second = (ok(_upload(giver, _photo()), 201) for _ in range(2))
    listing = giver.share(media_ids=[second["id"], first["id"]])
    assert [i["id"] for i in listing["images"]] == [second["id"], first["id"]]
    assert listing["image"]["id"] == second["id"]
    answer = thief.post(
        "/providers",
        {
            "name": "فرن",
            "kind": "bakery",
            "lat": 33.5,
            "lng": 36.3,
            "photo_media_id": first["id"],
        },
    )
    assert refused(answer, "VALIDATION_ERROR")["field"] == "photo_media_id"
    shop = giver.open_shop(photo_media_id=first["id"])
    assert shop["photo"]["w240"].endswith("_240.webp")


# --- STORAGE_PROVIDER=database ------------------------------------------------
@pytest.fixture
def in_database(world: World, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """The same app as it starts with this setting, without any folder to write to."""
    monkeypatch.setattr(settings, "storage_provider", "database")
    monkeypatch.setattr(settings, "local_media_root", "/proc/no/such/folder")
    storage.cache_clear()
    with TestClient(create_app()) as client:
        yield client
    storage.cache_clear()


def test_pictures_can_live_in_the_database(world: World, in_database: TestClient) -> None:
    image = ok(_upload(replace(world.person(), client=in_database), _photo()), 201)
    for name, width in (("w1280", 1280), ("w640", 640), ("w240", 240)):
        assert image[name].startswith("http://testserver/media/")
        answer = in_database.get(image[name])
        assert answer.status_code == 200 and answer.headers["content-type"] == "image/webp"
        assert answer.headers["cache-control"] == IMMUTABLE
        assert answer.headers["x-content-type-options"] == "nosniff"
        assert Image.open(io.BytesIO(answer.content)).width == width

    url = image["w240"]
    again = in_database.get(url, headers={"If-None-Match": in_database.get(url).headers["etag"]})
    assert again.status_code == 304 and not again.content
    assert in_database.head(url).status_code == 200
    refused(in_database.get("/media/" + "0" * 32 + "_240.webp"), "NOT_FOUND")


def test_the_database_takes_no_larger_picture_than_the_disk(
    world: World, in_database: TestClient
) -> None:
    raw = b"\xff" * (settings.max_upload_size_bytes + 1)
    refused(_upload(replace(world.person(), client=in_database), raw), "FILE_TOO_LARGE")


def test_a_database_that_fails_is_told_plainly(
    world: World, in_database: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A name longer than the column: PostgreSQL itself refuses to store it.
    monkeypatch.setattr("app.media.upload.file_name", lambda *_: "a" * 100)
    sent = _upload(replace(world.person(), client=in_database), _photo((300, 300)))
    refused(sent, "SERVICE_UNAVAILABLE")
