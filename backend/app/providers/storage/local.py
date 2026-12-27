"""Free default: a folder on this server, served by the API under ``/media``."""

from __future__ import annotations

import os
import uuid
from pathlib import Path

from app.providers.base import ProviderError

URL_PREFIX = "/media"


class LocalStorage:
    def __init__(self, root: str | Path, public_base_url: str = "") -> None:
        self._root = Path(root).resolve()
        self.public_base = public_base_url.rstrip("/") or None

    def save(self, data: bytes, key: str, content_type: str) -> None:
        destination = (self._root / key).resolve()
        if not destination.is_relative_to(self._root):
            raise ProviderError("storage key leaves the media folder")
        # Write beside the target and rename, so nobody can ever load half an image.
        partial = destination.with_name(f".{uuid.uuid4().hex}.part")
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            partial.write_bytes(data)
            os.replace(partial, destination)
        except OSError as exc:
            partial.unlink(missing_ok=True)
            raise ProviderError(f"local storage failed: {type(exc).__name__}") from exc
