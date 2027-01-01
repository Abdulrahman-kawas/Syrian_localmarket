"""Turn a photo from a phone into three small, clean WebP files."""

from __future__ import annotations

import io
import uuid
from dataclasses import dataclass

from PIL import Image, ImageCms, ImageOps, UnidentifiedImageError

from app.core.config import settings
from app.core.errors import AppError, invalid
from app.core.logging import get_logger
from app.providers.base import ProviderError
from app.providers.storage import storage

logger = get_logger("app.media")

# Longest side in pixels: full screen, card, list thumbnail.
SIZES = (1280, 640, 240)
_QUALITY = 80
_FORMATS = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
_SRGB = ImageCms.createProfile("sRGB")


@dataclass(frozen=True)
class StoredImage:
    """Size of the largest version, and the average colour to show while it loads."""

    width: int
    height: int
    color: str


def file_name(media_id: uuid.UUID, size: int) -> str:
    return f"{media_id.hex}_{size}.webp"


def process_upload(raw: bytes, declared_content_type: str, media_id: uuid.UUID) -> StoredImage:
    """Validate, clean, shrink and store one image.

    Runs in a worker thread (see app.api.media). The pixel count is read from the header
    and refused before anything is decoded, so a tiny file cannot unpack into gigabytes.
    Only pixels are carried over: location, camera and every other metadata is dropped.
    """
    _check(raw, declared_content_type)
    versions = _shrink(_decode(raw))
    try:
        for size, image in versions.items():
            storage().save(_encode(image), file_name(media_id, size), "image/webp")
    except ProviderError as exc:
        logger.error("image_store_failed", exc_info=exc)
        raise AppError("SERVICE_UNAVAILABLE", "Images cannot be stored right now") from exc
    largest = versions[SIZES[0]]
    red, green, blue = versions[SIZES[-1]].resize((1, 1), Image.Resampling.BOX).tobytes()
    return StoredImage(largest.width, largest.height, f"#{red:02x}{green:02x}{blue:02x}")


def small_copy(raw: bytes, declared_content_type: str) -> bytes:
    """A small, clean JPEG to send to an outside service. Nothing is stored, and where and
    with what the picture was taken stays here."""
    _check(raw, declared_content_type)
    image = _decode(raw)
    image.thumbnail((SIZES[1], SIZES[1]), Image.Resampling.LANCZOS, reducing_gap=2.0)
    return _encode(image, "JPEG")


def _check(raw: bytes, declared_content_type: str) -> None:
    if len(raw) > settings.max_upload_size_bytes:
        raise AppError("FILE_TOO_LARGE", max_mb=settings.max_upload_size_mb)
    if not raw or declared_content_type not in _FORMATS:
        raise AppError("UNSUPPORTED_MEDIA", "Send a JPEG, PNG or WebP image")


def _decode(raw: bytes) -> Image.Image:
    """Decode to upright sRGB pixels, no larger than needed."""
    try:
        image: Image.Image = Image.open(io.BytesIO(raw), formats=list(_FORMATS.values()))
        megapixels = image.width * image.height / 1_000_000
        if megapixels > settings.max_image_megapixels:
            raise invalid("file", f"more than {settings.max_image_megapixels} megapixels")
        # JPEG only: decode straight to 1/2, 1/4 or 1/8 while staying above the target.
        image.draft("RGB", (SIZES[0], SIZES[0]))
        image.load()
        profile = image.info.get("icc_profile")
        upright = ImageOps.exif_transpose(image)
        return _to_rgb(upright, profile)
    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        OSError,
        ValueError,
        SyntaxError,
        EOFError,
    ) as exc:
        raise AppError("UNSUPPORTED_MEDIA", "The file is not a readable image") from exc


def _to_rgb(image: Image.Image, profile: bytes | None) -> Image.Image:
    if image.has_transparency_data:
        image = image.convert("RGBA")
        page = Image.new("RGB", image.size, "white")
        page.paste(image, mask=image.getchannel("A"))
        image = page
    if profile:
        # iPhones save Display P3; without this, colours look dull on other screens.
        try:
            source = ImageCms.ImageCmsProfile(io.BytesIO(profile))
            converted = ImageCms.profileToProfile(image, source, _SRGB, outputMode="RGB")
            if converted is not None:
                return converted
        except (ImageCms.PyCMSError, OSError, ValueError):
            logger.info("image_profile_ignored")
    return image.convert("RGB")


def _shrink(image: Image.Image) -> dict[int, Image.Image]:
    """Each version is made from the one above it. Small images are never enlarged."""
    versions: dict[int, Image.Image] = {}
    for size in SIZES:
        image = image.copy()
        image.thumbnail((size, size), Image.Resampling.LANCZOS, reducing_gap=2.0)
        versions[size] = image
    return versions


def _encode(image: Image.Image, kind: str = "WEBP") -> bytes:
    # Rebuilt from pixels alone, so no metadata can ride along in `info`.
    clean = Image.frombytes("RGB", image.size, image.tobytes())
    buffer = io.BytesIO()
    clean.save(buffer, kind, quality=_QUALITY, **({"method": 4} if kind == "WEBP" else {}))
    return buffer.getvalue()
