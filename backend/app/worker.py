"""The background process: ``python -m app.worker``.

It ends claims and offers whose time is over, sends codes and push notifications, counts
what the market shows, and sweeps away what nobody needs. The API checks every deadline itself, so a worker that is
down delays messages but never lets a rule slip. Run as many as you like.
"""

from __future__ import annotations

import signal
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from types import FrameType
from typing import Any

from sqlalchemy import delete, exists, null, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import live
from app.core import clock
from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.db.session import SessionLocal
from app.models import (
    AccountCode,
    AuthSession,
    Claim,
    CustodyEvent,
    HandoverPresence,
    Listing,
    Notice,
    PartySnapshot,
    RateHits,
    SignInCode,
    User,
    WorkerBeat,
)
from app.reference import LIVE_STATES
from app.services import jobs, lifecycle, market, paid, products, verification, waits
from app.services.claims import AFTERWARDS

logger = get_logger("app.worker")

SENDERS = 8
BATCH = 200
KEEP_NOTICES = timedelta(days=90)
KEEP_UNVERIFIED = timedelta(days=7)
KEEP_CODES = timedelta(days=8)  # longer, because a code marks an unfinished sign-up


# --- Time is up ---------------------------------------------------------------
def end_overdue_claims(db: Session) -> int:
    """Each listing in its own short transaction, locked like everywhere else."""
    overdue = db.scalars(
        select(Claim.listing_id)
        .where(Claim.state.in_(LIVE_STATES), Claim.due_at <= clock.utcnow())
        .order_by(Claim.due_at)
        .limit(BATCH)
    ).all()
    db.commit()
    done = 0
    for listing_id in dict.fromkeys(overdue):
        try:
            lifecycle.expire_overdue(db, lifecycle.locked(db, listing_id))
            db.commit()
            done += 1
        except Exception as exc:  # noqa: BLE001 - the listings behind it must not wait
            db.rollback()
            logger.error(
                "claims_not_ended",
                extra={"extra_fields": {"listing": str(listing_id)}},
                exc_info=exc,
            )
    return done


def end_old_listings(db: Session) -> int:
    over = (
        select(Listing.id)
        .where(
            Listing.status.in_(("active", "reserved", "sold_out")),
            Listing.pickup_end <= clock.utcnow(),
        )
        .order_by(Listing.pickup_end)
        .limit(1000)
        .with_for_update(skip_locked=True, key_share=True)
    )
    done = db.execute(
        update(Listing)
        .where(Listing.id.in_(over.scalar_subquery()))
        .values(status="expired")
        .returning(Listing.id)
        .execution_options(synchronize_session=False)
    ).all()
    db.commit()
    return len(done)


# --- Sending ------------------------------------------------------------------
def send_due(db: Session, pool: ThreadPoolExecutor) -> int:
    # No more than can run at once, so a mail server that hangs holds up little else.
    taken = jobs.lease(db, SENDERS)
    list(pool.map(jobs.run, taken))
    return len(taken)


# --- Sweeping -----------------------------------------------------------------
def forget_unfinished_signups(db: Session) -> int:
    """People who never typed their code. Accounts carried over from the first version
    have no code row, so they are never touched."""
    ids = db.scalars(
        select(User.id)
        .where(
            User.verified_at.is_(None),
            User.deleted_at.is_(None),
            User.created_at < clock.utcnow() - KEEP_UNVERIFIED,
            exists().where(AccountCode.user_id == User.id),
        )
        .limit(1000)
    ).all()
    db.execute(delete(AccountCode).where(AccountCode.user_id.in_(ids)))
    db.execute(delete(User).where(User.id.in_(ids), User.verified_at.is_(None)))
    db.commit()
    return len(ids)


def sweep(db: Session) -> dict[str, int]:
    now = clock.utcnow()
    in_use = exists().where(Claim.id == HandoverPresence.claim_id, Claim.state.in_(LIVE_STATES))
    swept = {"signups": forget_unfinished_signups(db)}
    steps: dict[str, Any] = {
        "presence": delete(HandoverPresence).where(~in_use),
        "rate_hits": delete(RateHits).where(RateHits.expires_at < now),
        "notices": delete(Notice).where(Notice.created_at < now - KEEP_NOTICES),
        "codes": delete(AccountCode).where(AccountCode.created_at < now - KEEP_CODES),
        "sign_in_codes": delete(SignInCode).where(SignInCode.created_at < now - KEEP_CODES),
        "sessions": delete(AuthSession).where(
            or_(
                AuthSession.expires_at < now,
                AuthSession.revoked_at < now - timedelta(days=1),
            )
        ),
    }
    steps["addresses"] = (
        update(Claim)
        .where(Claim.delivery.is_not(None), Claim.closed_at < now - AFTERWARDS)
        .values(delivery=null())
    )
    # Numbers that were left for people who come, once nobody comes any more.
    steps["numbers"] = (
        update(Listing)
        .where(
            or_(Listing.keeper.is_not(None), Listing.contact_phone.is_not(None)),
            Listing.pickup_end < now - AFTERWARDS,
            Listing.qty_reserved == 0,
        )
        .values(keeper=null(), contact_phone=null())
    )
    steps["paid"] = paid.lapsed(now)
    if settings.custody_contact_days:
        steps["contacts"] = _forget_contacts(now - timedelta(days=settings.custody_contact_days))
    for name, statement in steps.items():
        result: Any = db.execute(statement.execution_options(synchronize_session=False))
        db.commit()
        swept[name] = result.rowcount
    return swept


def _forget_contacts(cutoff: datetime) -> Any:
    """Phone and e-mail of people with no recorded event since the cut-off."""
    recent = exists().where(
        CustodyEvent.recorded_at > cutoff,
        or_(
            CustodyEvent.actor_id == PartySnapshot.user_id,
            CustodyEvent.giver_id == PartySnapshot.user_id,
            CustodyEvent.receiver_id == PartySnapshot.user_id,
        ),
    )
    return (
        update(PartySnapshot)
        .where(PartySnapshot.created_at < cutoff, PartySnapshot.salt.is_not(None), ~recent)
        .values(phone=None, email=None, salt=None)
    )


def beat(db: Session) -> None:
    now = clock.utcnow()
    statement = insert(WorkerBeat).values(id=1, seen_at=now)
    db.execute(
        statement.on_conflict_do_update(index_elements=[WorkerBeat.id], set_={"seen_at": now})
    )
    db.commit()


# --- The loop -----------------------------------------------------------------
class Worker:
    """Runs each duty at its own pace until asked to stop."""

    def __init__(self) -> None:
        self.stopping = threading.Event()
        self._pool = ThreadPoolExecutor(SENDERS, thread_name_prefix="send")
        self._duties: list[tuple[float, Callable[[Session], Any]]] = [
            (1, lambda db: send_due(db, self._pool)),
            (5, end_overdue_claims),
            (10, end_old_listings),
            (10, waits.end_over),
            (10, beat),
            (5, products.count_titles),
            (30, products.carry_over),
            (60, market.write_facts),
            (600, verification.remind),
            (600, paid.remind),
            (600, sweep),
            (3600, market.close_months),
        ]
        self._next = [0.0] * len(self._duties)

    def step(self) -> None:
        """Whatever is due. A duty that found a full load of work goes again at once."""
        for index, (pause, duty) in enumerate(self._duties):
            if self.stopping.is_set() or time.monotonic() < self._next[index]:
                continue
            busy = False
            try:
                with SessionLocal() as db:
                    done = duty(db)
                    busy = isinstance(done, int) and done >= SENDERS
            except Exception as exc:  # noqa: BLE001 - e.g. the database restarts
                logger.error("duty_failed", exc_info=exc)
            self._next[index] = time.monotonic() + (0 if busy else pause)

    def run(self) -> None:
        logger.info("worker_started")
        with live.from_afar():
            while not self.stopping.is_set():
                self.step()
                self.stopping.wait(max(0.0, min(min(self._next) - time.monotonic(), 1.0)))
            self._pool.shutdown()
        logger.info("worker_stopped")

    def stop(self, _signal: int, _frame: FrameType | None) -> None:
        self.stopping.set()


def main() -> None:
    configure_logging("DEBUG" if settings.app_debug else "INFO")
    worker = Worker()
    signal.signal(signal.SIGTERM, worker.stop)
    signal.signal(signal.SIGINT, worker.stop)
    worker.run()


if __name__ == "__main__":
    main()
