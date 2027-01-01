"""Azure Communication Services email."""

from __future__ import annotations

from azure.communication.email import EmailClient
from azure.core.exceptions import AzureError

from app.providers.base import ProviderError


class AcsEmail:
    def __init__(self, *, connection_string: str, sender: str) -> None:
        self._client = EmailClient.from_connection_string(connection_string)
        self._sender = sender

    def send(self, to: str, subject: str, text: str, html: str | None = None) -> None:
        content = {"subject": subject, "plainText": text} | ({"html": html} if html else {})
        message = {
            "senderAddress": self._sender,
            "recipients": {"to": [{"address": to}]},
            "content": content,
        }
        try:
            self._client.begin_send(message).result(timeout=20)
        except AzureError as exc:
            raise ProviderError(f"acs email failed: {type(exc).__name__}") from exc
