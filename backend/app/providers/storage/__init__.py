"""Where processed images live. Keys are content-independent and never reused."""

from __future__ import annotations

from functools import lru_cache
from typing import Protocol

from app.core.config import settings

# Names are random and files never change, so every cache may keep them for ever.
IMMUTABLE = "public, max-age=31536000, immutable"
# Below this path the API serves the files that ``local`` and ``database`` keep.
URL_PREFIX = "/media"


class Storage(Protocol):
    @property
    def public_base(self) -> str | None:
        """Where phones load files from. None: from this API, under the host they called."""
        ...

    def save(self, data: bytes, key: str, content_type: str) -> None: ...


@lru_cache
def storage() -> Storage:
    if settings.storage_provider == "s3":
        from app.providers.storage.s3 import S3Storage

        return S3Storage(
            endpoint=settings.s3_endpoint,
            region=settings.s3_region,
            bucket=settings.s3_bucket,
            access_key=settings.s3_access_key,
            secret_key=settings.s3_secret_key,
            public_base_url=settings.media_public_base_url,
        )
    if settings.storage_provider == "azure":
        from app.providers.storage.azure_blob import AzureBlobStorage

        return AzureBlobStorage(
            connection_string=settings.azure_storage_connection_string,
            container=settings.azure_storage_container,
            public_base_url=settings.media_public_base_url,
        )
    if settings.storage_provider == "database":
        from app.providers.storage.database import DatabaseStorage

        return DatabaseStorage(settings.media_public_base_url)
    from app.providers.storage.local import LocalStorage

    return LocalStorage(settings.local_media_root, settings.media_public_base_url)
