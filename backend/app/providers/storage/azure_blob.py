"""Azure Blob Storage. The container must exist and be readable by the public or a CDN."""

from __future__ import annotations

from azure.core.exceptions import AzureError
from azure.storage.blob import BlobServiceClient, ContentSettings

from app.providers.base import ProviderError
from app.providers.storage import IMMUTABLE


class AzureBlobStorage:
    def __init__(self, *, connection_string: str, container: str, public_base_url: str) -> None:
        service = BlobServiceClient.from_connection_string(connection_string)
        self._container = service.get_container_client(container)
        self.public_base = public_base_url.rstrip("/") or str(self._container.url)

    def save(self, data: bytes, key: str, content_type: str) -> None:
        blob = self._container.get_blob_client(key)
        try:
            blob.upload_blob(
                data,
                content_settings=ContentSettings(
                    content_type=content_type, cache_control=IMMUTABLE
                ),
            )
        except AzureError as exc:
            raise ProviderError(f"azure storage failed: {type(exc).__name__}") from exc
