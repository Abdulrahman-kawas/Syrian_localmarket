"""WhatsApp through Azure Communication Services.

Sends a free-form text, which WhatsApp only delivers to people who wrote to the business
in the last 24 hours. Test with a new number before relying on it for sign-up codes.
"""

from __future__ import annotations

from azure.communication.messages import NotificationMessagesClient
from azure.communication.messages.models import TextNotificationContent
from azure.core.exceptions import AzureError

from app.providers.base import ProviderError


class AcsWhatsApp:
    def __init__(self, *, connection_string: str, channel_id: str) -> None:
        # from_connection_string exists at runtime; the SDK's type info omits it.
        self._client = NotificationMessagesClient.from_connection_string(  # type: ignore[attr-defined]
            connection_string
        )
        self._channel_id = channel_id

    def send_code(self, to: str, code: str) -> None:
        content = TextNotificationContent(
            channel_registration_id=self._channel_id, to=[to], content=code
        )
        try:
            self._client.send(content)
        except AzureError as exc:
            raise ProviderError(f"acs whatsapp failed: {type(exc).__name__}") from exc
