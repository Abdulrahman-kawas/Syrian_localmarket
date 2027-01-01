"""E-mail, used for account codes: always as plain text, and with a button where there is one."""

from __future__ import annotations

from functools import lru_cache
from typing import Protocol

from app.core.config import settings


class Email(Protocol):
    def send(self, to: str, subject: str, text: str, html: str | None = None) -> None: ...


@lru_cache
def email() -> Email | None:
    if settings.email_provider == "smtp":
        from app.providers.email.smtp import SmtpEmail

        return SmtpEmail(
            host=settings.smtp_host,
            port=settings.smtp_port,
            user=settings.smtp_user,
            password=settings.smtp_password,
            security=settings.smtp_security,
            sender=settings.email_from,
        )
    if settings.email_provider == "acs":
        from app.providers.email.acs import AcsEmail

        return AcsEmail(
            connection_string=settings.acs_connection_string, sender=settings.email_from
        )
    return None
