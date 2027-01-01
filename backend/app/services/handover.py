"""Proof that food changed hands (docs/CONTRACT.md section 8).

The receiver shows, the giver finishes. ``_judge`` decides whether a proof is good at a
given moment and changes nothing except the counters of wrong tries; ``finish`` (online)
and ``sync`` (the giver was offline) decide what follows from it.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core import clock, proof
from app.core.errors import AppError
from app.core.types import ts
from app.models import (
    Carrier,
    Claim,
    HandoverEventRow,
    HandoverPresence,
    Listing,
    Provider,
    User,
)
from app.reference import LIVE_STATES
from app.schemas.claims import HandoverEvent, SyncEvent
from app.services import custody, invoices, lifecycle, providers, trust
from app.services.claims import (
    CODE_TRIES,
    CODE_TRIES_BEFORE_LOCK,
    TYPE_TRIES,
    code_attempts_left,
    distance_to_pickup,
    free_unit,
    side_of,
    view,
)
from app.services.notices import member_ids, notify

PRESENCE_POLL_SECONDS = 4
TILES_POLL_SECONDS = 2
ABSENT_AFTER = timedelta(seconds=25)
PIN_LIFETIME = timedelta(seconds=120)
CODE_LOCK = timedelta(minutes=15)
CONFIRM_WINDOW = timedelta(hours=24)
SHIPPED_WINDOW = timedelta(hours=72)  # a company brought it, or should have (section 31)
SYNC_WINDOW = timedelta(hours=72)
FUTURE_SLACK = timedelta(minutes=2)


# --- Presence and tiles (8.3) -------------------------------------------------
def _presence(db: Session, claim_id: uuid.UUID) -> HandoverPresence:
    """The row of this claim, locked. It is small, short-lived and never waits for a claim."""
    db.execute(
        insert(HandoverPresence)
        .values(claim_id=claim_id, pin_ready=False, last_issued_step=0)
        .on_conflict_do_nothing()
    )
    return db.scalars(
        select(HandoverPresence)
        .where(HandoverPresence.claim_id == claim_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()


def _step_end(step: int) -> datetime:
    return datetime.fromtimestamp((step + 1) * proof.STEP_SECONDS, UTC)


def _claim_for(db: Session, claim_id: uuid.UUID, user: User, side: str) -> Claim:
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise AppError("NOT_FOUND")
    if side == "giver":
        providers.require_member(db, claim.provider_id, user)
    elif claim.claimant_id != user.id:
        raise AppError("FORBIDDEN")
    return claim


def presence(
    db: Session, claim_id: uuid.UUID, user: User, showing_step: int | None
) -> dict[str, Any]:
    """The receiver's phone reports what it shows and learns what to show next."""
    claim = _claim_for(db, claim_id, user, "receiver")
    now = clock.utcnow()
    row = _presence(db, claim_id)
    if row.pin_step is not None and row.pin_until and row.pin_until > now:
        show, changes_at = row.pin_step, row.pin_until
        if showing_step == row.pin_step:
            row.pin_ready = True
    else:
        show = max(proof.step_of(now.timestamp()), row.last_issued_step + 1)
        changes_at = _step_end(show)
    row.last_seen, row.showing_step, row.told_step = now, showing_step, show
    db.commit()
    return {
        "server_time": now,
        "show_step": show,
        "changes_at": changes_at,
        "tap_allowed": not claim.tap_used,
        "claim_state": claim.state,
        "poll_after_s": PRESENCE_POLL_SECONDS,
    }


def tiles(db: Session, claim_id: uuid.UUID, user: User) -> dict[str, Any]:
    """Nine numbers for the giver, once the receiver's phone surely shows the right one."""
    claim = _claim_for(db, claim_id, user, "giver")
    now = clock.utcnow()
    _require_reserved(claim, now)
    _require_here(claim, "giver")

    def answer(state: str, **extra: Any) -> dict[str, Any]:
        db.commit()
        base = {"state": state, "tiles": None, "expires_at": None}
        return {**base, "poll_after_s": TILES_POLL_SECONDS, **extra}

    if claim.tap_used:
        return answer("disabled")
    row = _presence(db, claim_id)
    if row.last_seen is None or now - row.last_seen > ABSENT_AFTER:
        return answer("receiver_absent")
    if row.pin_step is None or row.pin_until is None or row.pin_until <= now:
        row.pin_step = max(proof.step_of(now.timestamp()), row.last_issued_step + 1)
        row.pin_until = now + PIN_LIFETIME
        row.pin_ready = row.showing_step == row.pin_step and row.told_step == row.pin_step
    if not row.pin_ready:
        return answer("syncing")
    row.last_issued_step = row.pin_step
    numbers = proof.tiles(proof.live_key(claim_id), row.pin_step)
    return answer("ready", tiles=numbers, expires_at=row.pin_until)


# --- Judging a proof ----------------------------------------------------------
@dataclass(frozen=True)
class Verdict:
    """A good proof, or the error to answer with."""

    method: str
    strength: int = 0
    by_delegate: bool = False
    error: AppError | None = None


# The giver said that the company has it and the receiver that they got it: both have spoken.
ARRIVED = Verdict("attest", strength=2)


def _judge(db: Session, claim: Claim, event: HandoverEvent, at: datetime, *, live: bool) -> Verdict:
    """Is the proof good at moment ``at``? ``live`` is false for events that were synced."""
    if event.method == "qr":
        return _judge_qr(claim, event.qr or "", at)
    if event.method == "pickup_code":
        return _judge_code(claim, event.code or "", at)
    if event.method == "attest":
        return Verdict("attest", strength=1)
    row = _presence(db, claim.id)
    if event.method == "live_tap":
        return _judge_tap(claim, row, event.number or "", at)
    return _judge_typed(claim, row, event.number or "", at, live=live)


def _judge_qr(claim: Claim, text: str, at: datetime) -> Verdict:
    parsed = proof.parse_qr(text.strip())
    if parsed is None:
        return Verdict("qr", error=AppError("QR_INVALID"))
    if parsed.claim_id != claim.id:
        return Verdict("qr", error=AppError("QR_OTHER_CLAIM", claim_id=str(parsed.claim_id)))
    fresh = proof.qr_is_fresh(parsed, proof.live_key(claim.id), proof.step_of(at.timestamp()))
    return Verdict("qr", strength=3 if fresh else 2, by_delegate=not fresh)


def _judge_code(claim: Claim, code: str, at: datetime) -> Verdict:
    if claim.code_fails >= CODE_TRIES:
        return Verdict("pickup_code", error=AppError("PICKUP_CODE_DISABLED"))
    if claim.code_locked_until and claim.code_locked_until > at:
        locked = ts(claim.code_locked_until)
        return Verdict("pickup_code", error=AppError("PICKUP_CODE_LOCKED", locked_until=locked))
    if proof.same_code(code, proof.pickup_code(claim.id)):
        return Verdict("pickup_code", strength=2, by_delegate=True)
    claim.code_fails += 1
    if claim.code_fails == CODE_TRIES_BEFORE_LOCK:
        claim.code_locked_until = at + CODE_LOCK
    left = code_attempts_left(claim, at)
    return Verdict(
        "pickup_code", error=AppError("WRONG_CODE", method="pickup_code", attempts_left=left)
    )


def _pinned(row: HandoverPresence, at: datetime) -> list[str] | None:
    """The tiles on the giver's screen, while they count."""
    if row.pin_step is None or row.pin_until is None or row.pin_until <= at or not row.pin_ready:
        return None
    if row.last_issued_step != row.pin_step:
        return None
    return proof.tiles(proof.live_key(row.claim_id), row.pin_step)


def _judge_tap(claim: Claim, row: HandoverPresence, number: str, at: datetime) -> Verdict:
    if claim.tap_used:
        return Verdict("live_tap", error=AppError("TAP_DISABLED"))
    shown = _pinned(row, at)
    if shown is None:
        return Verdict("live_tap", error=AppError("TILES_EXPIRED"))
    assert row.pin_step is not None
    if proof.same_code(number, proof.live_number(proof.live_key(claim.id), row.pin_step)):
        return Verdict("live_tap", strength=2)
    claim.tap_used = True
    row.pin_until, row.pin_ready = None, False
    return Verdict("live_tap", error=AppError("WRONG_CODE", method="live_tap", attempts_left=0))


def _judge_typed(
    claim: Claim, row: HandoverPresence, number: str, at: datetime, *, live: bool
) -> Verdict:
    # Whoever sees nine tiles must not get five more guesses by typing them.
    if live and not claim.tap_used and number in (_pinned(row, at) or ()):
        return _judge_tap(claim, row, number, at)
    if claim.type_fails >= TYPE_TRIES:
        return Verdict("live_type", error=AppError("TYPE_DISABLED"))
    key, now_step = proof.live_key(claim.id), proof.step_of(at.timestamp())
    good = False
    for step in range(now_step - proof.STEP_TOLERANCE, now_step + proof.STEP_TOLERANCE + 1):
        if step > row.last_issued_step:
            good |= proof.same_code(number, proof.live_number(key, step))
    if good:
        return Verdict("live_type", strength=3 if live else 2)
    claim.type_fails += 1
    left = TYPE_TRIES - claim.type_fails
    return Verdict(
        "live_type", error=AppError("WRONG_CODE", method="live_type", attempts_left=left)
    )


# --- Finishing ----------------------------------------------------------------
def _require_reserved(claim: Claim, now: datetime) -> None:
    if claim.state == "awaiting_giver":
        raise AppError("AWAITING_GIVER")
    if claim.state == "completed":
        raise AppError("ALREADY_COMPLETED")
    if claim.state == "expired":
        raise AppError("HOLD_EXPIRED")
    if claim.state != "reserved":
        raise AppError("INVALID_STATE", state=claim.state)
    if claim.due_at and claim.due_at <= now and claim.sent_at is None:
        raise AppError("HOLD_EXPIRED")


def _require_here(claim: Claim, side: str) -> None:
    """Once a company has it, only its receiver can say that it arrived."""
    if claim.sent_at and side == "giver":
        raise AppError("ALREADY_SENT")


def _complete(
    db: Session,
    listing: Listing,
    claim: Claim,
    actor: User | None,
    side: str,
    verdict: Verdict,
    *,
    occurred_at: datetime,
    distance_m: int | None,
    keeper: bool = False,
) -> None:
    """Held units become handed ones. The caller settled that they are there. ``keeper``:
    whoever keeps it for the giver did this, on their own page (section 25). Without an
    ``actor`` nobody did: a company has had it for so long that it must have arrived."""
    now = clock.utcnow()
    sent = claim.sent_at is not None
    if not sent:  # otherwise they were handed to the company
        if claim.state == "reserved":
            listing.qty_reserved -= claim.quantity
        listing.qty_handed += claim.quantity
    claim.state, claim.end_reason, claim.due_at = "completed", None, None
    claim.method, claim.strength = verdict.method, verdict.strength
    claim.by_delegate = verdict.by_delegate
    claim.occurred_at, claim.completed_at, claim.closed_at = occurred_at, now, now
    claim.distance_m = distance_m
    if sent:
        giver = db.get(User, claim.handed_by) if claim.handed_by else None
    else:
        giver = actor if side == "giver" else lifecycle.household_giver(db, listing)
        claim.handed_by = giver.id if giver else None
    lifecycle.refresh_status(listing)
    attested = verdict.method == "attest" and verdict.strength < 2
    if attested:
        claim.confirm_side = "receiver" if side == "giver" else "giver"
        claim.confirm_by = now + (SHIPPED_WINDOW if sent else CONFIRM_WINDOW)
    elif verdict.method == "attest":
        claim.confirmed_at = now
    custody.record(
        db,
        listing,
        "attested" if attested else "handed_over",
        claim=claim,
        actor=actor,
        giver=giver,
        receiver=lifecycle.receiver_of(db, claim),
        method=verdict.method,
        strength=verdict.strength,
        by_delegate=verdict.by_delegate,
        distance_m=distance_m,
        occurred_at=occurred_at,
        **({"keeper": True} if keeper else {}),
    )
    others = [claim.claimant_id] if side == "giver" else member_ids(db, listing.provider_id)
    if keeper:
        others += member_ids(db, listing.provider_id)
    if actor is None:
        from app.services import shipping  # it needs the claims, which need this module

        assert claim.carrier_id
        shipping.tell(db, listing, claim, others, db.get_one(Carrier, claim.carrier_id), "ask")
    else:
        notify(
            db,
            others,
            "attest_needs_confirm" if attested else "handover_done",
            claim_id=claim.id,
            listing_id=listing.id,
            title=listing.title,
            until=ts(claim.confirm_by) if claim.confirm_by else None,
        )
    db.flush()
    if verdict.strength >= 2:
        trust.count(db, claim)
    db.execute(
        update(Provider)
        .where(Provider.id == listing.provider_id)
        .values(handovers_count=Provider.handovers_count + 1)
    )
    invoices.for_handover(db, listing, claim)


def presume(db: Session, listing: Listing, claim: Claim) -> None:
    """Nobody has heard of a parcel for a week: it is written down on the word of the giver,
    and its receiver can still say no."""
    assert claim.sent_at
    verdict = Verdict("attest", strength=1)
    _complete(
        db, listing, claim, None, "giver", verdict, occurred_at=claim.sent_at, distance_m=None
    )


def _note_failure(
    db: Session, listing: Listing, claim: Claim, actor: User, verdict: Verdict
) -> None:
    """Every wrong try is on record, but never the digits that were typed."""
    if verdict.error is None or verdict.error.code not in (
        "WRONG_CODE",
        "QR_INVALID",
        "QR_OTHER_CLAIM",
    ):
        return
    custody.record(
        db,
        listing,
        "proof_failed",
        claim=claim,
        actor=actor,
        receiver=lifecycle.receiver_of(db, claim),
        method=verdict.method,
        code=verdict.error.code,
    )


def _remember(
    db: Session, user: User, event: HandoverEvent, claim: Claim, result: str, error: AppError | None
) -> None:
    db.add(
        HandoverEventRow(
            user_id=user.id,
            client_event_id=event.client_event_id,
            claim_id=claim.id,
            result=result,
            code=error.code if error else None,
            details=error.details if error else {},
        )
    )
    db.flush()


def _earlier(db: Session, user: User, event: HandoverEvent) -> HandoverEventRow | None:
    return db.get(HandoverEventRow, (user.id, event.client_event_id))


def finish(db: Session, claim_id: uuid.UUID, user: User, event: HandoverEvent) -> dict[str, Any]:
    """Online: the giver presents a proof, or either side says that it happened."""
    listing, claim = lifecycle.locked_claim(db, claim_id)
    side = side_of(db, claim, user)
    if side == "receiver" and event.method != "attest":
        raise AppError("FORBIDDEN", "The giver finishes the handover")
    settle(db, listing, claim, user, side, event)
    return view(db, claim, user)


def settle(
    db: Session,
    listing: Listing,
    claim: Claim,
    user: User,
    side: str,
    event: HandoverEvent,
    *,
    keeper: bool = False,
) -> None:
    """Judge what was presented just now, and finish the handover if it is good."""
    before = _earlier(db, user, event)
    if before:
        if before.code:
            raise AppError(before.code, **before.details)
        return
    now = clock.utcnow()
    _require_reserved(claim, now)
    _require_here(claim, side)
    verdict = _judge(db, claim, event, now, live=True)
    if claim.sent_at and event.method == "attest":
        verdict = ARRIVED
    if verdict.error:
        _note_failure(db, listing, claim, user, verdict)
        _remember(db, user, event, claim, "rejected", verdict.error)
        db.commit()
        raise verdict.error
    _complete(
        db,
        listing,
        claim,
        user,
        side,
        verdict,
        occurred_at=now,
        distance_m=distance_to_pickup(listing, event.device_location),
        keeper=keeper,
    )
    _remember(db, user, event, claim, "completed", None)
    db.commit()


def confirm(
    db: Session, claim_id: uuid.UUID, user: User, agree: bool, note: str | None
) -> dict[str, Any]:
    """The other side's answer to an ``attest``."""
    listing, claim = lifecycle.locked_claim(db, claim_id)
    side = side_of(db, claim, user)
    now = clock.utcnow()
    if claim.state != "completed" or claim.confirm_side != side:
        raise AppError("INVALID_STATE", state=claim.state)
    if claim.confirm_by and claim.confirm_by <= now:
        raise AppError("INVALID_STATE", state=claim.state)
    claim.confirm_side = None
    if side == "giver" and claim.handed_by is None:
        claim.handed_by = user.id
    if agree:
        claim.strength, claim.confirmed_at = 2, now
        trust.count(db, claim)
    else:
        claim.disputed_at = now
        invoices.void(db, "disputed", claim_id=claim.id)
        other = (
            claim.claimant_id
            if side == "giver"
            else db.get_one(Provider, listing.provider_id).owner_id
        )
        lifecycle.open_report(
            db,
            "disputed_handover",
            listing=listing,
            claim=claim,
            reporter=user,
            against_id=other,
            note=note,
        )
    custody.record(
        db,
        listing,
        "confirmed" if agree else "disputed",
        claim=claim,
        actor=user,
        giver=db.get(User, claim.handed_by) if claim.handed_by else None,
        receiver=lifecycle.receiver_of(db, claim),
        method=claim.method,
        strength=claim.strength,
        side=side,
    )
    others = [claim.claimant_id] if side == "giver" else member_ids(db, listing.provider_id)
    notify(
        db,
        others,
        "handover_done" if agree else "handover_disputed",
        claim_id=claim.id,
        listing_id=listing.id,
        title=listing.title,
    )
    db.commit()
    return view(db, claim, user)


# --- Offline events (8.5) -----------------------------------------------------
def sync(db: Session, user: User, events: list[SyncEvent]) -> list[dict[str, Any]]:
    """Events in the order they happened; each one is settled on its own."""
    return [_sync_one(db, user, event) for event in events]


def _sync_one(db: Session, user: User, event: SyncEvent) -> dict[str, Any]:
    def answer(result: str, code: str | None, claim: Claim | None) -> dict[str, Any]:
        return {
            "client_event_id": event.client_event_id,
            "claim_id": event.claim_id,
            "result": result,
            "code": code,
            "claim": view(db, claim, user) if claim else None,
        }

    try:
        listing, claim = lifecycle.locked_claim(db, event.claim_id)
        side = side_of(db, claim, user)
        if side == "receiver" and event.method != "attest":
            raise AppError("FORBIDDEN")
    except AppError as refused:
        db.rollback()
        return answer("rejected", refused.code, None)
    before = _earlier(db, user, event)
    if before:
        db.rollback()
        return answer(before.result, before.code, claim)
    result, error = _settle_event(db, listing, claim, user, side, event)
    _remember(db, user, event, claim, result, error)
    db.commit()
    return answer(result, error.code if error else None, claim)


def _too_late_or_early(claim: Claim, event: HandoverEvent, now: datetime) -> AppError | None:
    if claim.accepted_at is None or claim.hold_expires_at is None:
        if claim.state == "awaiting_giver":
            return AppError("AWAITING_GIVER")
        return AppError("INVALID_STATE", state=claim.state)
    # The phone sends whole seconds, so compare with whole seconds.
    if event.occurred_at < claim.accepted_at.replace(microsecond=0):
        return AppError("VALIDATION_ERROR", field="occurred_at", issue="before it was accepted")
    if event.occurred_at > now + FUTURE_SLACK:
        return AppError("VALIDATION_ERROR", field="occurred_at", issue="in the future")
    if event.occurred_at > claim.hold_expires_at + lifecycle.GRACE:
        return AppError("HOLD_EXPIRED")
    if now > claim.hold_expires_at + SYNC_WINDOW:
        return AppError("HOLD_EXPIRED")
    return None


def _settle_event(
    db: Session, listing: Listing, claim: Claim, user: User, side: str, event: SyncEvent
) -> tuple[str, AppError | None]:
    now = clock.utcnow()
    if claim.state == "completed":
        return "already_completed", None
    if claim.sent_at and side == "giver":
        return "rejected", AppError("ALREADY_SENT")
    if event.method == "live_tap":
        issue = "tiles only work online"
        return "rejected", AppError("VALIDATION_ERROR", field="method", issue=issue)
    if refused := _too_late_or_early(claim, event, now):
        return "rejected", refused
    # Others may have run out of time meanwhile; this claim is what we are deciding about.
    lifecycle.expire_overdue(db, listing, keep=claim.id)
    verdict = _judge(db, claim, event, event.occurred_at, live=False)
    if verdict.error:
        _note_failure(db, listing, claim, user, verdict)
        if event.method == "qr":
            return "rejected", verdict.error
    if claim.state == "cancelled":
        if verdict.error:
            return "rejected", verdict.error
        _note_conflict(db, listing, claim, user, verdict, event)
        return "conflict", None
    if claim.state == "expired":
        blocked = _make_room(db, listing, claim, user, verdict, event)
        if blocked:
            return blocked, verdict.error
    final = ARRIVED if claim.sent_at else verdict
    if verdict.error:
        # A wrong number, yet the giver says it happened: ask the receiver.
        final = Verdict("attest", strength=1)
    _complete(
        db,
        listing,
        claim,
        user,
        side,
        final,
        occurred_at=event.occurred_at,
        distance_m=distance_to_pickup(listing, event.device_location),
    )
    lifecycle.lift_free_pause(db, claim.claimant_id)
    return ("downgraded" if verdict.error else "completed"), verdict.error


def _make_room(
    db: Session,
    listing: Listing,
    claim: Claim,
    user: User,
    verdict: Verdict,
    event: SyncEvent,
) -> str | None:
    """An expired claim gave its units back. Get them again, or say why that fails."""
    if claim.is_free:
        again = db.scalars(
            select(Claim).where(
                Claim.listing_id == listing.id,
                Claim.claimant_id == claim.claimant_id,
                Claim.id != claim.id,
                Claim.state.in_((*LIVE_STATES, "completed")),
            )
        ).first()
        if again and again.state == "completed":
            return "already_completed"
        if again:
            # They asked for the same portion again; the late proof answers both claims.
            _displace(db, listing, again, claim)
    if listing.available < claim.quantity:
        holders = [c for c in lifecycle.live_claims(db, listing.id) if c.id != claim.id]
        held = sum(holder.quantity for holder in holders)
        if listing.available + held < claim.quantity:
            if verdict.error is None:
                claim.no_show_excused = True
                _note_conflict(db, listing, claim, user, verdict, event)
                lifecycle.open_report(
                    db, "late_proof_conflict", listing=listing, claim=claim, reporter=user
                )
                lifecycle.lift_free_pause(db, claim.claimant_id)
            return "conflict"
        if verdict.error or verdict.method != "qr":
            if verdict.error is None:
                _note_conflict(db, listing, claim, user, verdict, event)
            return "conflict"
        for holder in sorted(holders, key=lambda c: (c.created_at, c.id), reverse=True):
            if listing.available >= claim.quantity:
                break
            _displace(db, listing, holder, claim)
    if claim.is_free:
        claim.unit_no = free_unit(db, listing)
    return None


def _displace(db: Session, listing: Listing, holder: Claim, winner: Claim) -> None:
    lifecycle.cancel(
        db,
        listing,
        holder,
        "displaced_by_proof",
        actor=None,
        event="displaced",
        tell=[holder.claimant_id],
        by_record_no=winner.record_no,
    )


def _note_conflict(
    db: Session, listing: Listing, claim: Claim, user: User, verdict: Verdict, event: SyncEvent
) -> None:
    custody.record(
        db,
        listing,
        "late_proof_conflict",
        claim=claim,
        actor=user,
        giver=user if claim.claimant_id != user.id else None,
        receiver=lifecycle.receiver_of(db, claim),
        method=verdict.method,
        strength=verdict.strength,
        occurred_at=event.occurred_at,
        state=claim.state,
    )
