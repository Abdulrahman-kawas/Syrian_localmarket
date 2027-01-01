"""The name somebody is shown under instead of their first name (contract 14.2).

Administrators and the custody record always keep the real one beside it.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core import clock
from app.core.arabic import fold, phrase
from app.core.config import settings
from app.core.errors import AppError, invalid
from app.core.text import has_long_number
from app.core.types import ts
from app.models import Listing, Provider, User
from app.reference import INDIVIDUAL
from app.services.feed import matches
from app.services.rude import is_rude

CHANGE_EVERY = timedelta(days=30)

_LINK = re.compile(r"@|://|www\.|[a-z0-9-]+\.[a-z]{2,}")
# Folded, without the article. Latin ones are looked for inside the text too.
_LATIN_ROLES = ("admin", "support", "verified", "moderator", "official")
_ARABIC_ROLES = frozenset(
    "ادمن ادمين مدير اداره مشرف دعم موثق موثوق رسمي سبورت".split()  # noqa: SIM905
)
_LOOKALIKES = str.maketrans("013457@$", "oieastas")


def changeable_from(user: User) -> datetime | None:
    """When a new alias may be set; None means now."""
    if user.alias_set_at is None:
        return None
    opens = user.alias_set_at + CHANGE_EVERY
    return opens if opens > clock.utcnow() else None


def _claims_a_role(text: str) -> bool:
    words = phrase(text)
    app = [name for name in map(phrase, (settings.app_name_ar, settings.app_name_en)) if name]
    if not _ARABIC_ROLES.isdisjoint(words.split()) or any(
        f" {name} " in f" {words} " for name in app
    ):
        return True
    # The same with spaces, dots or digits between and instead of the letters.
    joined = "".join(re.findall(r"\w", fold(text)))
    if joined in _ARABIC_ROLES or joined in {name.replace(" ", "") for name in app}:
        return True
    latin = re.sub(r"[^a-z]", "", joined.translate(_LOOKALIKES))
    return any(role in latin for role in _LATIN_ROLES)


def _belongs_to_a_business(db: Session, text: str) -> bool:
    known = db.scalars(
        select(Provider.name).where(
            Provider.kind != INDIVIDUAL,
            Provider.checked_at.is_not(None),
            matches(func.ar_tokens(Provider.name), text),
        )
    )
    wanted = phrase(text)
    return any(phrase(name or "") == wanted for name in known)


def check(db: Session, text: str) -> None:
    if not phrase(text):
        raise invalid("alias", "needs letters")
    plain = fold(text)
    reason = None
    if has_long_number(plain):
        reason = "digits"
    elif _LINK.search(plain):
        reason = "link"
    elif _claims_a_role(text):
        reason = "role"
    elif is_rude(text):
        reason = "rude"
    elif _belongs_to_a_business(db, text):
        reason = "business"
    if reason:
        raise AppError("ALIAS_NOT_ALLOWED", reason=reason)


def change(db: Session, user: User, text: str | None) -> None:
    """Set or remove it. Offers from this person's home show it at once."""
    if text is not None:
        check(db, text)
    # Offers first, as everywhere else, then the person.
    homes = select(Provider.id).where(Provider.owner_id == user.id, Provider.kind == INDIVIDUAL)
    offers = db.scalars(
        select(Listing.id)
        .where(Listing.provider_id.in_(homes))
        .order_by(Listing.id)
        .with_for_update(key_share=True)
    ).all()
    db.refresh(user, with_for_update={"key_share": True})
    if text == user.alias:
        return
    if text is not None:
        opens = changeable_from(user)
        if opens:
            raise AppError("ALIAS_TOO_SOON", until=ts(opens))
        user.alias_set_at = clock.utcnow()
    user.alias = text
    db.execute(
        update(Listing)
        .where(Listing.id.in_(offers))
        .values(provider_name=text)
        .execution_options(synchronize_session=False)
    )
