"""Any mail server, including a free one you run yourself."""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage

from app.providers.base import DEFAULT_TIMEOUT_SECONDS, ProviderError


class SmtpEmail:
    def __init__(
        self, *, host: str, port: int, user: str, password: str, security: str, sender: str
    ) -> None:
        self._host = host
        self._port = port
        self._user = user
        self._password = password
        self._security = security
        self._sender = sender

    def send(self, to: str, subject: str, text: str, html: str | None = None) -> None:
        message = EmailMessage()
        message["From"] = self._sender
        message["To"] = to
        message["Subject"] = subject
        message.set_content(text)
        if html:
            message.add_alternative(html, subtype="html")
        try:
            with self._connect() as server:
                if self._security == "starttls":
                    server.starttls(context=ssl.create_default_context())
                if self._user:
                    server.login(self._user, self._password)
                server.send_message(message)
        except (smtplib.SMTPException, OSError) as exc:
            raise ProviderError(f"smtp failed: {type(exc).__name__}") from None

    def _connect(self) -> smtplib.SMTP:
        if self._security == "tls":
            return smtplib.SMTP_SSL(
                self._host,
                self._port,
                timeout=DEFAULT_TIMEOUT_SECONDS,
                context=ssl.create_default_context(),
            )
        return smtplib.SMTP(self._host, self._port, timeout=DEFAULT_TIMEOUT_SECONDS)
