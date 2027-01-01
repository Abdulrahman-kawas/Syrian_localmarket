"""Work that waits for the outside world: codes and push notifications.

A job is leased before it runs, so any number of workers may share the table and a worker
that dies loses nothing: the job simply comes due again. Delivery is "at least once".
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core import clock, proof
from app.core.config import settings
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models import AccountCode, Device, Job, Notice, SignInCode, User
from app.providers.base import ProviderError
from app.providers.email import email
from app.providers.push import PushMessage, PushOutcome, push
from app.providers.whatsapp import whatsapp
from app.services import alerts, texts

logger = get_logger("app.jobs")

LEASE = timedelta(seconds=90)
MAX_ATTEMPTS = 8
_LAST_WAIT = timedelta(hours=1)
# Nobody wants to be woken by news from this morning; the inbox still has it.
PUSH_IS_NEWS_FOR = timedelta(hours=1)


def lease(db: Session, limit: int) -> list[int]:
    """Take due jobs for this worker. Others skip them until the lease runs out."""
    now = clock.utcnow()
    due = (
        select(Job.id)
        .where(Job.dead_at.is_(None), Job.run_at <= now)
        .order_by(Job.run_at)
        .limit(limit)
        .with_for_update(skip_locked=True)
    )
    taken = db.scalars(
        update(Job)
        .where(Job.id.in_(due.scalar_subquery()))
        .values(attempts=Job.attempts + 1, run_at=now + LEASE)
        .returning(Job.id)
        .execution_options(synchronize_session=False)
    ).all()
    db.commit()
    return list(taken)


def run(job_id: int) -> bool:
    """Do one leased job. True when it is finished for good."""
    with SessionLocal() as db:
        job = db.get(Job, job_id)
        if job is None:
            return True
        try:
            _KINDS[job.kind](db, job)
        except Exception as exc:  # noqa: BLE001 - one bad job must not stop the others
            db.rollback()
            _failed(db, job_id, exc)
            return False
        db.execute(delete(Job).where(Job.id == job_id))
        db.commit()
        return True


def _failed(db: Session, job_id: int, exc: Exception) -> None:
    job = db.get_one(Job, job_id, populate_existing=True)
    now = clock.utcnow()
    # Our own errors are safe to show; anything else might quote an address.
    job.last_error = str(exc)[:500] if isinstance(exc, ProviderError) else type(exc).__name__
    if job.attempts >= MAX_ATTEMPTS:
        job.dead_at = now
    else:
        job.run_at = now + min(timedelta(seconds=5 * 2**job.attempts), _LAST_WAIT)
    db.commit()
    logger.error(
        "job_failed",
        extra={"extra_fields": {"job": job_id, "kind": job.kind, "attempts": job.attempts}},
        exc_info=exc,
    )


# --- Codes --------------------------------------------------------------------
def _send_code(db: Session, job: Job) -> None:
    code = db.get(AccountCode, uuid.UUID(job.payload["code_id"]))
    if code is None or code.used_at or code.expires_at <= clock.utcnow():
        return  # too late to be of use
    digits, target, channel = proof.account_code(code.id), code.target, code.channel
    subject, text = texts.code_email(job.payload.get("locale", "ar"), code.purpose, digits)
    db.commit()  # no transaction stays open while a mail server thinks
    if channel == "email":
        sender = email()
        if sender is None:
            raise ProviderError("EMAIL_PROVIDER is none")
        sender.send(target, subject, text)
    else:
        phone = whatsapp()
        if phone is None:
            raise ProviderError("WHATSAPP_PROVIDER is none")
        phone.send_code(target, digits)


def _way_in(address: str, digits: str) -> str | None:
    """The link of the button. What follows the # stays in the browser: no server on the way
    writes it down. Only with a fixed address, never the one that a request names."""
    if not settings.site_url:
        return None
    ticket = proof.b64url(f"{digits}{address}".encode())
    return f"{settings.site_url.rstrip('/')}/account.html#go={ticket}"


def _send_sign_in_code(db: Session, job: Job) -> None:
    code = db.get(SignInCode, uuid.UUID(job.payload["code_id"]))
    if code is None or code.used_at or code.expires_at <= clock.utcnow():
        return
    digits, target = proof.account_code(code.id), code.target
    db.commit()
    sender = email()
    if sender is None:
        raise ProviderError("EMAIL_PROVIDER is none")
    sender.send(
        target, *texts.sign_in_email(job.payload["locale"], digits, _way_in(target, digits))
    )


# --- Push ---------------------------------------------------------------------
def _send_push(db: Session, job: Job) -> None:
    service = push()
    messages = _messages(db, job.payload, clock.utcnow()) if service else []
    db.commit()
    if service is None or not messages:
        return
    outcomes = service.send(messages)
    gone = [
        message.token
        for message, outcome in zip(messages, outcomes, strict=True)
        if outcome is PushOutcome.unregistered
    ]
    if gone:
        db.execute(delete(Device).where(Device.token.in_(gone)))
    failed = [
        message.token
        for message, outcome in zip(messages, outcomes, strict=True)
        if outcome is PushOutcome.failed
    ]
    if failed:
        # Only these phones try again; the others have it already.
        job.payload = {**job.payload, "tokens": failed}
        db.commit()
        raise ProviderError(f"{len(failed)} of {len(messages)} pushes failed")


def _messages(db: Session, payload: dict[str, Any], now: datetime) -> list[PushMessage]:
    rows = db.execute(
        select(Notice, Device, User.locale)
        .join(User, User.id == Notice.user_id)
        .join(Device, Device.user_id == User.id)
        .where(
            Notice.id.in_([uuid.UUID(key) for key in payload["notice_ids"]]),
            Notice.read_at.is_(None),
            Notice.created_at > now - PUSH_IS_NEWS_FOR,
        )
    ).all()
    only = payload.get("tokens")
    messages = []
    for notice, device, locale in rows:
        if only is not None and device.token not in only:
            continue
        title, body = texts.push(notice.type, locale, notice.data)
        ids = {key: str(value) for key, value in notice.data.items() if key.endswith("_id")}
        data = {"type": notice.type, "notice_id": str(notice.id), **ids}
        messages.append(PushMessage(device.token, device.platform, title, body, data))
    return messages


_KINDS = {
    "code": _send_code,
    "sign_in_code": _send_sign_in_code,
    "push": _send_push,
    "shop_news": alerts.spread,
}
