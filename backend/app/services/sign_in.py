"""Getting in with an address: one press at Google, or a code by e-mail (contract 18.1).

An address opens the account that proved it, and no other. The first time makes the
account; there is no password and no separate sign-up.

Whoever asks for codes or types wrong ones is counted by network, so that nobody can shut
a person out by using up their tries. All networks together have a ceiling as well.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import clock, google_id, proof
from app.core.config import settings
from app.core.email import email_key
from app.core.errors import AppError
from app.models import SignInCode, User
from app.schemas.accounts import EmailVerifyIn, GoogleIn
from app.services import accounts, notices
from app.services.accounts import CODE_SECONDS, GRACE_SECONDS, RESEND_SECONDS, slow_down

CODES_PER_NETWORK, CODES_IN_ALL = 5, 15  # a day
TRIES_PER_NETWORK, TRIES_IN_ALL = 5, 15  # for one code
_DAY = timedelta(days=1)


# --- Google -------------------------------------------------------------------
def with_google(db: Session, data: GoogleIn) -> dict[str, Any]:
    who = google_id.check(data.credential)

    def run() -> dict[str, Any]:
        _one_at_a_time(db, email_key(who.email))
        user = db.scalars(select(User).where(User.google_sub == who.sub)).first()
        if user is None:
            user = _holder(db, who.email)
            if not who.vouched or (user and user.google_sub):
                # Google does not run this mailbox, or it belonged to another account
                # there. A code shows whose it is now.
                raise AppError("GOOGLE_REFUSED", reason="use_email", email=who.email)
        if user is None:
            names = _names(data, who.first_name, who.last_name)
            user = accounts.new_with_address(db, who.email, *names, data.locale)
        user.google_sub = who.sub
        return _open(db, user)

    return _settled(db, run)


# --- A code by e-mail ---------------------------------------------------------
def start(db: Session, address: str, locale: str, network: str) -> dict[str, Any]:
    """The same answer whether or not an account has this address."""
    if not email_is_on():
        raise AppError("FEATURE_OFF", feature="email")
    key, now = email_key(address), clock.utcnow()
    _one_at_a_time(db, key)
    sent = db.execute(
        select(SignInCode.created_at, SignInCode.network)
        .where(SignInCode.email_key == key, SignInCode.created_at > now - _DAY)
        .order_by(SignInCode.created_at.desc())
    ).all()
    everywhere = [row.created_at for row in sent]
    here = [row.created_at for row in sent if row.network == network]
    for times, most in ((here, CODES_PER_NETWORK), (everywhere, CODES_IN_ALL)):
        if len(times) >= most:
            raise slow_down((times[most - 1] + _DAY - now).total_seconds())
    waited = (now - here[0]).total_seconds() if here else RESEND_SECONDS
    if waited < RESEND_SECONDS:
        raise slow_down(RESEND_SECONDS - waited)
    code = SignInCode(
        email_key=key,
        target=address,
        network=network,
        tries={},
        created_at=now,
        expires_at=now + timedelta(seconds=CODE_SECONDS),
    )
    db.add(code)
    db.flush()
    if settings.email_provider != "none":
        notices.enqueue(db, "sign_in_code", {"code_id": str(code.id), "locale": locale})
    db.commit()
    holder = _holder(db, address)
    shown = (
        settings.app_env == "development"
        and settings.email_provider == "none"
        # Whoever tries a trial server knows the example administrator's address too.
        and not (holder and holder.role == "admin")
    )
    return {
        "expires_in": CODE_SECONDS,
        "resend_after": RESEND_SECONDS,
        "dev_code": proof.account_code(code.id) if shown else None,
        "button": settings.email_provider != "none" and bool(settings.site_url),
    }


def email_is_on() -> bool:
    """On a developer's machine the code is in the answer instead of an e-mail."""
    return settings.email_provider != "none" or not settings.is_deployed


def with_code(db: Session, data: EmailVerifyIn, network: str) -> dict[str, Any]:
    key = email_key(data.email)

    def run() -> dict[str, Any]:
        _one_at_a_time(db, key)
        code = _right_code(db, key, data.code, network)
        user = _holder(db, data.email)
        if user is None:
            names = _names(data, None, None)
            # As it was typed when the code was sent, for that is what the code proved.
            user = accounts.new_with_address(db, code.target, *names, data.locale)
        if data.credential:
            _remember_google(db, user, data.credential, key)
        code.used_at = code.used_at or clock.utcnow()
        return _open(db, user)

    return _settled(db, run)


def confirm_it_is_me(db: Session, user: User, digits: str, network: str) -> None:
    """A code for the account's own address, before something that cannot be undone."""
    if user.email_key is None or user.email_verified_at is None:
        raise AppError("CODE_EXPIRED")
    code = _right_code(db, user.email_key, digits, network)
    if code.used_at:
        raise AppError("CODE_EXPIRED")
    code.used_at = clock.utcnow()


def _right_code(db: Session, key: str, digits: str, network: str) -> SignInCode:
    """The code these digits belong to. Several may be on their way, one per network, and
    a phone changes its network between asking and typing, so each of them is good."""
    now = clock.utcnow()
    waiting = db.scalars(
        select(SignInCode)
        .where(SignInCode.email_key == key, SignInCode.expires_at > now)
        .order_by(SignInCode.id.desc())
        .with_for_update()
    ).all()
    usable = [
        code
        for code in waiting
        # A phone that never saw the answer to its success may ask once more.
        if (code.used_at is None or code.used_at + timedelta(seconds=GRACE_SECONDS) > now)
        and _tries_left(code, network) > 0
    ]
    if not usable:
        raise AppError("CODE_EXPIRED")
    right = [code for code in usable if proof.same_code(digits, proof.account_code(code.id))]
    if right:
        return right[0]
    for code in usable:
        code.tries = code.tries | {network: code.tries.get(network, 0) + 1}
    left = max(_tries_left(code, network) for code in usable)
    db.commit()
    raise AppError("WRONG_CODE", method="email", attempts_left=left)


def _tries_left(code: SignInCode, network: str) -> int:
    return min(
        TRIES_PER_NETWORK - code.tries.get(network, 0), TRIES_IN_ALL - sum(code.tries.values())
    )


def _remember_google(db: Session, user: User, credential: str, key: str) -> None:
    """After a code proved the address: the next time one press at Google is enough."""
    if user.google_sub:
        return
    try:
        who = google_id.check(credential)
    except AppError:
        return  # the code alone decides
    known = db.scalar(select(User.id).where(User.google_sub == who.sub))
    if email_key(who.email) == key and known is None:
        user.google_sub = who.sub


# --- Accounts -----------------------------------------------------------------
def _holder(db: Session, address: str) -> User | None:
    return accounts.proven_holder(db, User.email_key, email_key(address))


def _names(data: GoogleIn | EmailVerifyIn, first: str | None, last: str | None) -> tuple[str, str]:
    """What the person typed; otherwise they are asked, with what Google knows filled in."""
    if data.first_name and data.last_name:
        return data.first_name, data.last_name
    raise AppError(
        "NAME_NEEDED", first_name=data.first_name or first, last_name=data.last_name or last
    )


def _open(db: Session, user: User) -> dict[str, Any]:
    tokens = accounts.open_session(db, user)
    db.commit()
    return tokens


def _one_at_a_time(db: Session, key: str) -> None:
    """Two requests for one address wait for each other, before there is a row to lock."""
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(key, 7420618))))


def _settled(db: Session, run: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    """Once more if another way in made the same account in this very moment."""
    try:
        return run()
    except IntegrityError:
        db.rollback()
        return run()
