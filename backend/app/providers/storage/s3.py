"""Any S3-compatible bucket: Cloudflare R2, Backblaze B2, MinIO, AWS S3, ...

Only PutObject is needed, so requests are signed here (AWS Signature Version 4) rather
than shipping the whole AWS SDK.
"""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import Mapping
from datetime import UTC, datetime
from urllib.parse import quote, urlsplit

import httpx

from app.providers.base import ProviderError, http_client
from app.providers.storage import IMMUTABLE


def _hmac(key: bytes, message: str) -> bytes:
    return hmac.new(key, message.encode(), hashlib.sha256).digest()


def sign_put(
    *,
    url: str,
    headers: Mapping[str, str],
    payload_sha256: str,
    region: str,
    access_key: str,
    secret_key: str,
    now: datetime,
) -> dict[str, str]:
    """Return ``headers`` plus the ones that authenticate a PUT to ``url``."""
    parts = urlsplit(url)
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    day = stamp[:8]
    signed = {
        **{name.lower(): " ".join(value.split()) for name, value in headers.items()},
        "host": parts.netloc,
        "x-amz-content-sha256": payload_sha256,
        "x-amz-date": stamp,
    }
    names = ";".join(sorted(signed))
    canonical = "\n".join(
        [
            "PUT",
            parts.path,
            "",
            *(f"{name}:{signed[name]}" for name in sorted(signed)),
            "",
            names,
            payload_sha256,
        ]
    )
    scope = f"{day}/{region}/s3/aws4_request"
    to_sign = "\n".join(
        ["AWS4-HMAC-SHA256", stamp, scope, hashlib.sha256(canonical.encode()).hexdigest()]
    )
    key = _hmac(
        _hmac(_hmac(_hmac(b"AWS4" + secret_key.encode(), day), region), "s3"), "aws4_request"
    )
    signature = _hmac(key, to_sign).hex()
    signed["authorization"] = (
        f"AWS4-HMAC-SHA256 Credential={access_key}/{scope},"
        f"SignedHeaders={names},Signature={signature}"
    )
    return signed


class S3Storage:
    def __init__(
        self,
        *,
        endpoint: str,
        region: str,
        bucket: str,
        access_key: str,
        secret_key: str,
        public_base_url: str,
        client: httpx.Client | None = None,
    ) -> None:
        self._bucket_url = f"{endpoint.rstrip('/')}/{quote(bucket)}"
        self._region = region
        self._access_key = access_key
        self._secret_key = secret_key
        self.public_base = public_base_url.rstrip("/")
        self._client = client or http_client()

    def save(self, data: bytes, key: str, content_type: str) -> None:
        path = quote(key, safe="/-_.~")
        url = f"{self._bucket_url}/{path}"
        headers = sign_put(
            url=url,
            headers={"content-type": content_type, "cache-control": IMMUTABLE},
            payload_sha256=hashlib.sha256(data).hexdigest(),
            region=self._region,
            access_key=self._access_key,
            secret_key=self._secret_key,
            now=datetime.now(UTC),
        )
        try:
            response = self._client.put(url, content=data, headers=headers)
        except httpx.HTTPError as exc:
            raise ProviderError(f"s3 unreachable: {type(exc).__name__}") from None
        if response.status_code != httpx.codes.OK:
            raise ProviderError(f"s3 answered {response.status_code}")
