"""One-time codes over WhatsApp."""

from __future__ import annotations

from functools import lru_cache
from typing import Protocol

from app.core.config import settings


class WhatsApp(Protocol):
    def send_code(self, to: str, code: str) -> None:
        """``to`` is an international number such as +963944000000."""
        ...


@lru_cache
def whatsapp() -> WhatsApp | None:
    if settings.whatsapp_provider == "acs":
        from app.providers.whatsapp.acs import AcsWhatsApp

        return AcsWhatsApp(
            connection_string=settings.acs_connection_string,
            channel_id=settings.acs_whatsapp_channel_id,
            template=settings.acs_whatsapp_template,
            language=settings.acs_whatsapp_template_language,
        )
    return None
