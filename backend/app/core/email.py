"""One mailbox, however its address is written (contract 18.1)."""

from __future__ import annotations

# One service under two names. It ignores dots and everything from a "+" on.
_GOOGLE_MAIL = frozenset({"gmail.com", "googlemail.com"})


def _split(address: str) -> tuple[str, str]:
    local, _, domain = address.strip().lower().rpartition("@")
    return local, domain


def email_key(address: str) -> str:
    """What two addresses of the same mailbox have in common. Only for comparing: people
    are written to at the address they typed."""
    local, domain = _split(address)
    if domain in _GOOGLE_MAIL:
        local, domain = local.partition("+")[0].replace(".", ""), "gmail.com"
    return f"{local}@{domain}"


def is_google_mail(address: str) -> bool:
    return _split(address)[1] in _GOOGLE_MAIL
