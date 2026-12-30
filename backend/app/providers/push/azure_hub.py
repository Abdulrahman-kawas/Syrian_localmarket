"""Azure Notification Hubs data-plane client (SAS auth + REST direct send).

No official Python data-plane SDK exists, so this signs requests with a SAS token and
POSTs directly to the hub.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import time
import urllib.parse
from typing import Any

import httpx

from app.core.logging import get_logger
from app.providers.base import http_client
from app.providers.push import PushMessage, PushOutcome

logger = get_logger("app.push.azure_hub")

_API_VERSION = "2015-01"


def parse_connection_string(conn: str) -> tuple[str, str, str]:
    parts = dict(p.split("=", 1) for p in conn.split(";") if "=" in p)
    endpoint = parts["Endpoint"].replace("sb://", "https://").rstrip("/")
    return endpoint, parts["SharedAccessKeyName"], parts["SharedAccessKey"]


def sas_token(uri: str, key_name: str, key: str, ttl_seconds: int = 3600) -> str:
    encoded_uri = urllib.parse.quote_plus(uri.lower())
    expiry = int(time.time()) + ttl_seconds
    to_sign = f"{encoded_uri}\n{expiry}".encode()
    signature = base64.b64encode(hmac.new(key.encode("utf-8"), to_sign, hashlib.sha256).digest())
    sig = urllib.parse.quote_plus(signature)
    return f"SharedAccessSignature sr={encoded_uri}&sig={sig}&se={expiry}&skn={key_name}"


class AzureHubPush:
    def __init__(
        self, *, connection_string: str, hub: str, client: httpx.Client | None = None
    ) -> None:
        endpoint, self._key_name, self._key = parse_connection_string(connection_string)
        self._uri = f"{endpoint}/{hub}"
        self._client = client or http_client()

    def send(self, messages: list[PushMessage]) -> list[PushOutcome]:
        return [self._send_one(message) for message in messages]

    def _send_one(self, message: PushMessage) -> PushOutcome:
        alert = {"title": message.title, "body": message.body}
        payload: dict[str, Any]
        if message.platform == "ios":
            fmt, payload = "apple", {"aps": {"alert": alert}, "data": message.data}
        else:
            # Google switched the older "gcm" form off in 2024.
            fmt, payload = "fcmV1", {"message": {"notification": alert, "data": message.data}}
        headers = {
            "Authorization": sas_token(self._uri, self._key_name, self._key),
            "Content-Type": "application/json;charset=utf-8",
            "ServiceBusNotification-Format": fmt,
            "ServiceBusNotification-DeviceHandle": message.token,
        }
        url = f"{self._uri}/messages/?direct&api-version={_API_VERSION}"
        try:
            response = self._client.post(url, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            logger.error("push_failed", extra={"extra_fields": {"error": type(exc).__name__}})
            return PushOutcome.failed
        if response.is_success:
            return PushOutcome.sent
        logger.error("push_refused", extra={"extra_fields": {"status": response.status_code}})
        if response.status_code == httpx.codes.GONE:
            return PushOutcome.unregistered
        return PushOutcome.failed
