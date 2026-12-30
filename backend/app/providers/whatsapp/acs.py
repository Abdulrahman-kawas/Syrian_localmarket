"""WhatsApp through Azure Communication Services.

WhatsApp only delivers free text to people who wrote to the business in the last day, so
a first code must be an approved template of the category "authentication". Its text has
one variable, the code, and its button "copy code" takes the same value.
"""

from __future__ import annotations

from typing import Any

from azure.communication.messages import NotificationMessagesClient
from azure.communication.messages.models import (
    MessageTemplate,
    MessageTemplateQuickAction,
    MessageTemplateText,
    TemplateNotificationContent,
    WhatsAppMessageTemplateBindings,
    WhatsAppMessageTemplateBindingsButton,
    WhatsAppMessageTemplateBindingsComponent,
)
from azure.core.exceptions import AzureError

from app.providers.base import ProviderError


class AcsWhatsApp:
    def __init__(
        self,
        *,
        connection_string: str,
        channel_id: str,
        template: str,
        language: str,
        client: Any = None,
    ) -> None:
        # from_connection_string exists at runtime; the SDK's type info omits it.
        self._client = client or NotificationMessagesClient.from_connection_string(  # type: ignore[attr-defined]
            connection_string
        )
        self._channel_id = channel_id
        self._template = template
        self._language = language

    def send_code(self, to: str, code: str) -> None:
        template = MessageTemplate(
            name=self._template,
            language=self._language,
            template_values=[
                MessageTemplateText(name="code", text=code),
                MessageTemplateQuickAction(name="copy", text=code),
            ],
            bindings=WhatsAppMessageTemplateBindings(
                body=[WhatsAppMessageTemplateBindingsComponent(ref_value="code")],
                buttons=[WhatsAppMessageTemplateBindingsButton(sub_type="url", ref_value="copy")],
            ),
        )
        content = TemplateNotificationContent(
            channel_registration_id=self._channel_id, to=[to], template=template
        )
        try:
            self._client.send(content)
        except AzureError as exc:
            raise ProviderError(f"acs whatsapp failed: {type(exc).__name__}") from exc
