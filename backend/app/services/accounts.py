"""Sessions, the account itself, and sign-up with a password (docs/CONTRACT.md section 5).

Getting in with Google or a code by e-mail is ``app.services.sign_in``.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, null, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import live
from app.core import clock, proof, security
from app.core.config import settings
from app.core.email import email_key
from app.core.errors import AppError, invalid
from app.core.text import normalize_phone
from app.models import (
    AccountCode,
    AuthSession,
    Claim,
    Conversation,
    ConversationRead,
    Device,
    Listing,
    Message,
    Notice,
    Provider,
    ProviderMember,
    User,
    Verification,
)
from app.reference import INDIVIDUAL, LIVE_STATES
from app.schemas.accounts import MePatch, SignupIn
from app.services import alias, lifecycle, notices, verification

CODE_SECONDS = 600
RESEND_SECONDS = 60
CODE_TRIES = 5
CODES_PER_DAY = 5
REFRESH_DAYS = 90
# A phone on a weak network may never see the answer to a request that succeeded.
LOGIN_CANDIDATES = 5  # accounts with one typed number whose password is compared
GRACE_SECONDS = 60
DELETED_NAME = "محذوف"
_REAL = ("first_name", "last_name")
NO_PASSWORD = "!"  # noqa: S105 - matches no password


# --- Looking people up --------------------------------------------------------
def new_with_address(db: Session, address: str, first: str, last: str, locale: str) -> User:
    """For somebody who has just proven this address. Whoever only typed it loses it."""
    others = db.scalars(
        select(User)
        .where(User.email_key == email_key(address), User.email_verified_at.is_(None))
        .order_by(User.id)
        .with_for_update()
    ).all()
    for other in others:
        if other.verified_at:
            other.email = None
        else:
            db.execute(delete(AccountCode).where(AccountCode.user_id == other.id))
            db.delete(other)
    db.flush()
    now = clock.utcnow()
    user = User(
        first_name=first,
        last_name=last,
        email=address,
        password_hash=NO_PASSWORD,
        locale=locale,
        verified_at=now,
        email_verified_at=now,
    )
    db.add(user)
    db.flush()
    return user


def _identify(identifier: str) -> tuple[Any, str] | None:
    """Which column an identifier belongs to, and its stored form."""
    if "@" in identifier:
        return User.email_key, email_key(identifier)
    phone = normalize_phone(identifier)
    return (User.phone, phone) if phone else None


def _holders(db: Session, column: Any, value: str) -> list[User]:
    """Active accounts with this number or address: first whoever proved it, then others
    that only typed it."""
    proven = User.phone_verified_at if column is User.phone else User.email_verified_at
    rows = db.scalars(
        select(User)
        .where(column == value, User.verified_at.is_not(None))
        .order_by(proven.is_(None), User.created_at, User.id)
    )
    return list(rows)


def _active(db: Session, column: Any, value: str) -> User | None:
    return next(iter(_holders(db, column, value)), None)


def proven_holder(db: Session, column: Any, value: str) -> User | None:
    proven = User.phone_verified_at if column is User.phone else User.email_verified_at
    return db.scalars(select(User).where(column == value, proven.is_not(None))).first()


def required_phone(raw: str, field: str = "phone") -> str:
    phone = normalize_phone(raw)
    if phone is None:
        raise invalid(field, "not a phone number")
    return phone


# --- Codes --------------------------------------------------------------------
def _provider_of(channel: str) -> str:
    return settings.email_provider if channel == "email" else settings.whatsapp_provider


def _dev_code(code: AccountCode) -> str | None:
    """Shown in the answer on a developer's machine, where nothing can be sent."""
    if settings.app_env == "development" and _provider_of(code.channel) == "none":
        return proof.account_code(code.id)
    return None


def _latest_code(db: Session, user_id: uuid.UUID, purpose: str) -> AccountCode | None:
    return db.scalars(
        select(AccountCode)
        .where(AccountCode.user_id == user_id, AccountCode.purpose == purpose)
        .order_by(AccountCode.created_at.desc(), AccountCode.id.desc())
        .limit(1)
        .with_for_update()
    ).first()


def _new_code(db: Session, user: User, purpose: str, channel: str) -> AccountCode:
    now = clock.utcnow()
    target = user.email if channel == "email" else user.phone
    assert target
    day_ago = now - timedelta(days=1)
    sent = db.scalars(
        select(AccountCode.created_at)
        .where(AccountCode.target == target, AccountCode.created_at > day_ago)
        .order_by(AccountCode.created_at.desc())
    ).all()
    if len(sent) >= CODES_PER_DAY:
        wait = sent[CODES_PER_DAY - 1] + timedelta(days=1) - now
        raise slow_down(wait.total_seconds())
    code = AccountCode(
        user_id=user.id,
        purpose=purpose,
        channel=channel,
        target=target,
        created_at=now,
        expires_at=now + timedelta(seconds=CODE_SECONDS),
    )
    db.add(code)
    db.flush()
    if _provider_of(channel) != "none":
        notices.enqueue(db, "code", {"code_id": str(code.id), "locale": user.locale})
    return code


def slow_down(seconds: float) -> AppError:
    wait = max(1, int(seconds) + 1)
    return AppError("RATE_LIMITED", headers={"Retry-After": str(wait)}, retry_after_s=wait)


def _check_code(db: Session, code: AccountCode | None, digits: str) -> AccountCode:
    """The code when the digits are right. A wrong try is counted before refusing."""
    now = clock.utcnow()
    if code is None or code.expires_at <= now or code.attempts >= CODE_TRIES:
        raise AppError("CODE_EXPIRED")
    if code.used_at and code.used_at + timedelta(seconds=GRACE_SECONDS) <= now:
        raise AppError("CODE_EXPIRED")
    if not proof.same_code(digits, proof.account_code(code.id)):
        code.attempts += 1
        left = CODE_TRIES - code.attempts
        db.commit()
        raise AppError("WRONG_CODE", method=code.channel, attempts_left=left)
    return code


# --- Sign-up ------------------------------------------------------------------
def _refuse_if_taken(db: Session, phone: str | None, email: str | None, channel: str) -> None:
    """An owner who never proved a number loses it to whoever does; nobody else can."""
    holder = _active(db, User.phone, phone) if phone else None
    if holder and (holder.phone_verified_at or channel != "whatsapp"):
        raise AppError("PHONE_TAKEN")
    holder = _active(db, User.email_key, email_key(email)) if email else None
    if holder and (holder.email_verified_at or channel != "email"):
        raise AppError("EMAIL_TAKEN")


def _require_passwords() -> None:
    if settings.password_sign_in != "all":
        raise AppError("FEATURE_OFF", feature="password")


def signup(db: Session, data: SignupIn) -> dict[str, Any]:
    _require_passwords()
    phone = required_phone(data.phone)
    email = data.email.strip().lower() if data.email else None
    if data.channel == "email" and email is None:
        raise invalid("email", "needed to receive the code by e-mail")
    if _provider_of(data.channel) == "none" and settings.is_deployed:
        raise AppError("FEATURE_OFF", feature=data.channel)
    _refuse_if_taken(db, phone, email, data.channel)
    user = User(
        first_name=data.first_name,
        last_name=data.last_name,
        phone=phone,
        email=email,
        password_hash=security.hash_password(data.password),
        locale=data.locale,
    )
    db.add(user)
    db.flush()
    code = _new_code(db, user, "verify", data.channel)
    db.commit()
    return _code_sent(code)


def _code_sent(code: AccountCode) -> dict[str, Any]:
    return {
        "user_id": code.user_id,
        "channel": code.channel,
        "expires_in": CODE_SECONDS,
        "resend_after": RESEND_SECONDS,
        "dev_code": _dev_code(code),
    }


def resend(db: Session, user_id: uuid.UUID) -> dict[str, Any]:
    _require_passwords()
    user = db.get(User, user_id)
    if user is None or user.verified_at or user.deleted_at:
        raise AppError("NOT_FOUND")
    last = _latest_code(db, user.id, "verify")
    if last is None:
        raise AppError("NOT_FOUND")
    waited = (clock.utcnow() - last.created_at).total_seconds()
    if waited < RESEND_SECONDS:
        raise slow_down(RESEND_SECONDS - waited)
    code = _new_code(db, user, "verify", last.channel)
    db.commit()
    return _code_sent(code)


def verify(db: Session, user_id: uuid.UUID, digits: str) -> dict[str, Any]:
    _require_passwords()
    code = _check_code(db, _latest_code(db, user_id, "verify"), digits)
    user = db.get_one(User, user_id, with_for_update={"key_share": True}, populate_existing=True)
    if user.deleted_at:
        raise AppError("CODE_EXPIRED")
    now = clock.utcnow()
    if user.verified_at is None:
        _refuse_if_taken(db, user.phone, user.email, code.channel)
        _take_over(db, user, code.channel)
        user.verified_at = now
        if code.channel == "email":
            user.email_verified_at = now
        else:
            user.phone_verified_at = now
        code.used_at = now
    try:
        tokens = open_session(db, user)
        db.commit()
    except IntegrityError as exc:
        # Somebody finished signing up with the same number in this very moment.
        db.rollback()
        by_phone = "uq_users_phone" in str(exc.orig)
        raise AppError("PHONE_TAKEN" if by_phone else "EMAIL_TAKEN") from None
    return tokens


def _take_over(db: Session, user: User, channel: str) -> None:
    """The proven owner gets the number; the earlier, unproven one is told."""
    if channel == "whatsapp":
        assert user.phone
        for holder in _holders(db, User.phone, user.phone):
            holder.phone = None
            notices.notify(db, [holder.id], "phone_moved")
    else:
        assert user.email_key
        for holder in _holders(db, User.email_key, user.email_key):
            holder.email = None
    db.flush()


# --- Sessions -----------------------------------------------------------------
def open_session(db: Session, user: User) -> dict[str, Any]:
    if user.suspended_at:
        raise AppError("ACCOUNT_SUSPENDED")
    now = clock.utcnow()
    session = AuthSession(
        user_id=user.id, number=1, rotated_at=now, expires_at=now + timedelta(days=REFRESH_DAYS)
    )
    db.add(session)
    db.flush()
    return _tokens(db, user, session)


def _tokens(db: Session, user: User, session: AuthSession) -> dict[str, Any]:
    return {
        "access_token": security.create_access_token(user.id, session.id),
        "expires_in": security.ACCESS_TOKEN_SECONDS,
        "refresh_token": security.create_refresh_token(session.id, session.number),
        "user": me(db, user),
    }


def login(db: Session, identifier: str, password: str) -> dict[str, Any]:
    found = _identify(identifier)
    holders = _holders(db, *found) if found else []
    everybody = settings.password_sign_in == "all"
    if not holders:
        if everybody:
            _continue_signup(db, found, password)
        security.verify_password(password, security.DUMMY_HASH)
    for user in holders[:LOGIN_CANDIDATES]:
        # Compared for everybody, so that nobody learns who is an administrator.
        right = security.verify_password(password, _comparable(user.password_hash))
        if right and (everybody or user.role == "admin"):
            tokens = open_session(db, user)
            db.commit()
            return tokens
    raise AppError("INVALID_CREDENTIALS")


def _comparable(password_hash: str) -> str:
    """An account without a password takes as long as one with a wrong one."""
    return security.DUMMY_HASH if password_hash == NO_PASSWORD else password_hash


def _continue_signup(db: Session, found: tuple[Any, str] | None, password: str) -> None:
    """Right password on an unfinished sign-up: send a fresh code and say so."""
    if found is None:
        return
    column, value = found
    waiting = db.scalars(
        select(User)
        .where(column == value, User.verified_at.is_(None), User.deleted_at.is_(None))
        .order_by(User.created_at.desc())
        .limit(3)
    ).all()
    for user in waiting:
        if not security.verify_password(password, user.password_hash):
            continue
        last = _latest_code(db, user.id, "verify")
        channel = last.channel if last else ("email" if user.email else "whatsapp")
        fresh = last and (clock.utcnow() - last.created_at).total_seconds() < RESEND_SECONDS
        if not fresh:
            _new_code(db, user, "verify", channel)
            db.commit()
        raise AppError("NOT_VERIFIED", user_id=str(user.id), channel=channel)


def refresh(db: Session, token: str) -> dict[str, Any]:
    """Swap a refresh token. The previous one still works for a minute."""
    parsed = security.read_refresh_token(token)
    if parsed is None:
        raise AppError("REFRESH_INVALID")
    session_id, number = parsed
    session = db.get(AuthSession, session_id, with_for_update=True)
    now = clock.utcnow()
    if session is None or session.revoked_at or session.expires_at <= now:
        raise AppError("REFRESH_INVALID")
    user = db.get_one(User, session.user_id)
    if user.deleted_at or user.suspended_at:
        raise AppError("ACCOUNT_SUSPENDED" if user.suspended_at else "REFRESH_INVALID")
    repeated = (
        number == session.number - 1 and (now - session.rotated_at).total_seconds() < GRACE_SECONDS
    )
    if number == session.number:
        session.number += 1
        session.rotated_at = now
        session.expires_at = now + timedelta(days=REFRESH_DAYS)
    elif not repeated:
        # An old token came back: somebody copied it. Both holders must sign in again.
        session.revoked_at = now
        db.commit()
        raise AppError("REFRESH_INVALID")
    tokens = _tokens(db, user, session)
    db.commit()
    return tokens


def logout(db: Session, token: str) -> None:
    parsed = security.read_refresh_token(token)
    if parsed:
        db.execute(
            update(AuthSession)
            .where(AuthSession.id == parsed[0], AuthSession.revoked_at.is_(None))
            .values(revoked_at=clock.utcnow())
        )
        db.commit()


def revoke_sessions(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=clock.utcnow())
    )


# --- Password -----------------------------------------------------------------
def forgot(db: Session, identifier: str) -> dict[str, Any]:
    _require_passwords()
    found = _identify(identifier)
    user = _active(db, *found) if found else None
    dev_code = None
    if user:
        channel = _reset_channel(user, by_email="@" in identifier)
        last = _latest_code(db, user.id, "reset") if channel else None
        waiting = last and (clock.utcnow() - last.created_at).total_seconds() < RESEND_SECONDS
        if channel and not waiting:
            try:
                last = _new_code(db, user, "reset", channel)
            except AppError:
                last = None  # over the daily limit; the answer must not differ
            db.commit()
        dev_code = _dev_code(last) if last else None
    return {"expires_in": CODE_SECONDS, "dev_code": dev_code}


def _reset_channel(user: User, *, by_email: bool) -> str | None:
    """Only a proven address may reset a password. Prefer the one the person typed."""
    usable = [
        channel
        for channel, proven in (
            ("email", user.email and user.email_verified_at),
            ("whatsapp", user.phone and user.phone_verified_at),
        )
        if proven and (_provider_of(channel) != "none" or not settings.is_deployed)
    ]
    wanted = "email" if by_email else "whatsapp"
    return wanted if wanted in usable else next(iter(usable), None)


def reset_password(db: Session, identifier: str, digits: str, new_password: str) -> None:
    _require_passwords()
    found = _identify(identifier)
    user = _active(db, *found) if found else None
    if user is None:
        raise AppError("WRONG_CODE", method="email", attempts_left=CODE_TRIES - 1)
    code = _check_code(db, _latest_code(db, user.id, "reset"), digits)
    if code.used_at:
        raise AppError("CODE_EXPIRED")
    code.used_at = clock.utcnow()
    user.password_hash = security.hash_password(new_password)
    revoke_sessions(db, user.id)
    db.commit()


# --- The account --------------------------------------------------------------
def me(db: Session, user: User) -> dict[str, Any]:
    providers = db.execute(
        select(Provider.id, Provider.name, Provider.kind, Provider.chat_open, ProviderMember.role)
        .join(ProviderMember, ProviderMember.provider_id == Provider.id)
        .where(ProviderMember.user_id == user.id)
        .order_by(Provider.kind != INDIVIDUAL, Provider.id)
    ).all()
    mine = [row.id for row in providers]
    counts = db.execute(
        select(
            select(func.count())
            .where(Claim.claimant_id == user.id, Claim.state.in_(LIVE_STATES))
            .scalar_subquery()
            .label("live_claims"),
            _completed_pickups(user.id).label("completed_pickups"),
            select(func.count())
            .where(Claim.handed_by == user.id, Claim.state == "completed")
            .scalar_subquery()
            .label("completed_handovers"),
            select(func.count())
            .where(Notice.user_id == user.id, Notice.read_at.is_(None))
            .scalar_subquery()
            .label("unread_notices"),
            _unread_messages(user.id, mine).label("unread_messages"),
        )
    ).one()
    now = clock.utcnow()
    return {
        "id": user.id,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "alias": user.alias,
        "alias_change_from": alias.changeable_from(user),
        "bill_to": user.bill_to,
        "chat_open": user.chat_open,
        "verified": user.checked_at is not None,
        "phone": user.phone,
        "phone_verified": user.phone_verified_at is not None,
        "email": user.email,
        "email_verified": user.email_verified_at is not None,
        "locale": user.locale,
        "governorate": user.governorate,
        "role": user.role,
        "providers": [row._asdict() for row in providers],
        "free_paused_until": _future(user.free_paused_until, now),
        "home_claims_paused_until": _future(user.home_claims_paused_until, now),
        **counts._asdict(),
    }


def _future(moment: datetime | None, now: datetime) -> datetime | None:
    return moment if moment and moment > now else None


def _completed_pickups(user_id: uuid.UUID) -> Any:
    """Pickups the person did not dispute."""
    return (
        select(func.count())
        .where(
            Claim.claimant_id == user_id,
            Claim.state == "completed",
            Claim.disputed_at.is_(None),
        )
        .scalar_subquery()
    )


def completed_pickups(db: Session, user_id: uuid.UUID) -> int:
    return db.scalar(select(_completed_pickups(user_id))) or 0


def _unread_messages(user_id: uuid.UUID, provider_ids: list[uuid.UUID]) -> Any:
    seen = (
        select(ConversationRead.read_at)
        .where(
            ConversationRead.conversation_id == Conversation.id,
            ConversationRead.user_id == user_id,
        )
        .correlate(Conversation)
        .scalar_subquery()
    )
    return (
        select(func.count())
        .select_from(Message)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .where(
            or_(
                (Conversation.receiver_id == user_id) & Message.from_giver,
                Conversation.provider_id.in_(provider_ids) & ~Message.from_giver,
            ),
            or_(seen.is_(None), Message.created_at > seen),
        )
        .scalar_subquery()
    )


def update_me(db: Session, user: User, patch: MePatch) -> dict[str, Any]:
    given = {name: getattr(patch, name) for name in patch.model_fields_set}
    for field, value in given.items():
        if value is None and field not in ("governorate", "alias", "phone", "bill_to"):
            raise invalid(field, "cannot be empty")
    if "alias" in given:
        alias.change(db, user, given.pop("alias"))
    renamed = any(given.get(name, getattr(user, name)) != getattr(user, name) for name in _REAL)
    if renamed and user.checked_at:
        # Somebody checked the old name, not this one.
        verification.mark_person(db, user, None)
    if "phone" in given:
        _change_phone(db, user, given.pop("phone"))
    if patch.bill_to:
        typed = patch.bill_to
        given["bill_to"] = {"name": typed.name, "tax_no": typed.tax_no or None}
    turned = given.get("chat_open", user.chat_open) != user.chat_open
    for field, value in given.items():
        setattr(user, field, value)
    db.commit()
    if turned:
        live.again([user.id])
    return me(db, user)


def _change_phone(db: Session, user: User, raw: str | None) -> None:
    """A number somebody typed: shown to people they deal with, but not proven."""
    phone = required_phone(raw) if raw else None
    if phone == user.phone:
        return
    if phone and proven_holder(db, User.phone, phone):
        raise AppError("PHONE_TAKEN")
    user.phone, user.phone_verified_at = phone, None


def set_device(db: Session, user: User, platform: str, token: str) -> None:
    if settings.push_provider == "none":
        raise AppError("FEATURE_OFF", feature="push")
    device = db.scalars(select(Device).where(Device.token == token)).first()
    if device is None:
        device = Device(token=token)
        db.add(device)
    device.user_id = user.id
    device.platform = platform
    db.commit()


def confirm_password(user: User, password: str) -> None:
    if not security.verify_password(password, _comparable(user.password_hash)):
        raise AppError("INVALID_CREDENTIALS")


def delete_me(db: Session, user: User) -> None:
    """Forget the person. What they gave and took stays in the custody record. The caller
    has checked that it is them."""
    from app.services import alerts, invoices, paid, waits

    owned = db.scalars(select(Provider.id).where(Provider.owner_id == user.id)).all()
    live = db.scalar(
        select(func.count()).where(
            Claim.state.in_(LIVE_STATES),
            or_(Claim.claimant_id == user.id, Claim.provider_id.in_(owned)),
        )
    )
    if live:
        raise AppError("HAS_LIVE_CLAIMS", count=live)
    paid.leave(db, user, owned)
    open_listings = db.scalars(
        select(Listing.id).where(
            Listing.provider_id.in_(owned), Listing.status.not_in(("withdrawn", "expired"))
        )
    ).all()
    for listing_id in open_listings:
        lifecycle.withdraw(db, lifecycle.locked(db, listing_id), user, cancel_claims=False)
    db.execute(
        update(Listing)
        .where(
            Listing.provider_id.in_(owned),
            or_(Listing.keeper.is_not(None), Listing.contact_phone.is_not(None)),
        )
        .values(keeper=null(), contact_phone=null())
    )
    now = clock.utcnow()
    waits.forget(db, user.id)
    alerts.leave(db, user, list(owned))
    invoices.forget(db, user, owned)
    revoke_sessions(db, user.id)
    db.execute(delete(Device).where(Device.user_id == user.id))
    db.execute(
        update(Claim)
        .where(Claim.claimant_id == user.id, Claim.delivery.is_not(None))
        .values(delivery=null())
    )
    db.execute(
        delete(ProviderMember).where(
            ProviderMember.user_id == user.id, ProviderMember.role == "staff"
        )
    )
    # The name a home was shown under goes with the person; the custody record keeps it.
    alias.change(db, user, None)
    verification.mark_person(db, user, None)
    db.execute(
        delete(Verification).where(
            Verification.user_id == user.id, Verification.provider_id.is_(None)
        )
    )
    user.first_name, user.last_name, user.alias_set_at = DELETED_NAME, "", None
    user.phone = user.email = user.governorate = user.google_sub = None
    user.password_hash = NO_PASSWORD
    user.phone_verified_at = user.email_verified_at = None
    user.deleted_at = now
    db.commit()
