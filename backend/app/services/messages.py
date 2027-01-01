"""Conversations about a listing between one receiver and the side that gives."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, aliased

from app.core import clock
from app.core.errors import AppError, invalid
from app.core.ids import uuid7
from app.core.pages import decode_cursor, encode_cursor, page
from app.models import (
    Claim,
    Conversation,
    ConversationRead,
    Listing,
    Message,
    Notice,
    Provider,
    ProviderMember,
    User,
    Wait,
)
from app.reference import INDIVIDUAL, LIVE_STATES
from app.schemas.messages import ConversationIn, MessageIn
from app.services import blocks, claims, listings, providers
from app.services.notices import member_ids, notify

STAYS_OPEN = timedelta(hours=48)
_Owner = aliased(User)
_SHOWN_NAME = func.coalesce(User.alias, User.first_name)


# --- May they talk? -----------------------------------------------------------
def _is_open(claim: Claim | None, listing: Listing, now: datetime) -> bool:
    """Until 48 hours after the claim, or after the offer when nobody claimed yet."""
    if claim is None:
        gone = listing.status in ("withdrawn", "hidden")
        return not gone and listing.pickup_end + STAYS_OPEN > now
    if claim.accepted_at is None:
        return False
    if claim.state in LIVE_STATES:
        return True
    ended = claim.completed_at or claim.closed_at
    return ended is not None and ended + STAYS_OPEN > now


def _blocked(db: Session, receiver_id: uuid.UUID, provider: Provider) -> bool:
    found = blocks.between(receiver_id, provider.id, provider.owner_id, provider.kind)
    return bool(db.scalar(select(found)))


# --- Opening ------------------------------------------------------------------
def start(db: Session, user: User, data: ConversationIn) -> tuple[dict[str, Any], bool]:
    """The conversation, and whether it is new."""
    if [data.claim_id, data.listing_id, data.wait_id].count(None) != 2:
        raise invalid("claim_id", "send claim_id, listing_id or wait_id")
    claim: Claim | None = None
    if data.claim_id:
        claim = db.get(Claim, data.claim_id)
        if claim is None:
            raise AppError("NOT_FOUND")
        claims.side_of(db, claim, user)
        listing, receiver_id = db.get_one(Listing, claim.listing_id), claim.claimant_id
    elif data.wait_id:
        # Somebody waits in line, and the shop writes first (section 24).
        wait = db.get(Wait, data.wait_id)
        if wait is None:
            raise AppError("NOT_FOUND")
        listing, receiver_id = db.get_one(Listing, wait.listing_id), wait.user_id
        providers.require_member(db, listing.provider_id, user)
    else:
        assert data.listing_id
        listing, receiver_id = listings.visible(db, data.listing_id, user), user.id
        if providers.role_in(db, listing.provider_id, user):
            raise AppError("OWN_LISTING")
    known = _find(db, listing.id, receiver_id)
    if known:
        return _describe(db, [known], user)[0], False

    provider = db.get_one(Provider, listing.provider_id)
    claim = claim or _latest_claim(db, listing.id, receiver_id)
    if _blocked(db, receiver_id, provider):
        raise AppError("BLOCKED")
    if (claim is None and provider.kind == INDIVIDUAL) or not _is_open(
        claim, listing, clock.utcnow()
    ):
        raise AppError("CHAT_NOT_OPEN")
    now = clock.utcnow()
    made = db.scalar(
        insert(Conversation)
        .values(
            id=uuid7(),
            listing_id=listing.id,
            provider_id=provider.id,
            receiver_id=receiver_id,
            claim_id=claim.id if claim else None,
            last_message_at=now,
            created_at=now,
        )
        .on_conflict_do_nothing()
        .returning(Conversation.id)
    )
    db.commit()
    conversation = _find(db, listing.id, receiver_id)
    assert conversation
    return _describe(db, [conversation], user)[0], made is not None


def _find(db: Session, listing_id: uuid.UUID, receiver_id: uuid.UUID) -> Conversation | None:
    return db.scalars(
        select(Conversation).filter_by(listing_id=listing_id, receiver_id=receiver_id)
    ).first()


def _latest_claim(db: Session, listing_id: uuid.UUID, receiver_id: uuid.UUID) -> Claim | None:
    return db.scalars(
        select(Claim)
        .where(Claim.listing_id == listing_id, Claim.claimant_id == receiver_id)
        .order_by(Claim.id.desc())
        .limit(1)
    ).first()


# --- Listing ------------------------------------------------------------------
def search(db: Session, user: User, limit: int, cursor: str | None) -> dict[str, Any]:
    mine = select(ProviderMember.provider_id).where(ProviderMember.user_id == user.id)
    query = (
        select(Conversation)
        .where(or_(Conversation.receiver_id == user.id, Conversation.provider_id.in_(mine)))
        .order_by(Conversation.last_message_at.desc(), Conversation.id.desc())
        .limit(limit + 1)
    )
    before = decode_cursor(cursor, datetime, uuid.UUID)
    if before:
        moment, key = before
        query = query.where(
            or_(
                Conversation.last_message_at < moment,
                and_(Conversation.last_message_at == moment, Conversation.id < key),
            )
        )
    result = page(
        list(db.scalars(query).all()),
        limit,
        lambda row: encode_cursor(row.last_message_at.isoformat(), row.id),
    )
    result["items"] = _describe(db, result["items"], user)
    return result


def _describe(db: Session, rows: Sequence[Conversation], user: User) -> list[dict[str, Any]]:
    if not rows:
        return []
    ids = [row.id for row in rows]
    facts = {
        fact.id: fact
        for fact in db.execute(
            select(
                Conversation.id,
                Listing,
                Claim,
                Provider.kind,
                Provider.name,
                _SHOWN_NAME.label("receiver_name"),
                func.coalesce(_Owner.alias, _Owner.first_name).label("owner_name"),
                blocks.between(
                    Conversation.receiver_id, Provider.id, Provider.owner_id, Provider.kind
                ).label("blocked"),
            )
            .join(Listing, Listing.id == Conversation.listing_id)
            .join(Provider, Provider.id == Conversation.provider_id)
            .join(User, User.id == Conversation.receiver_id)
            .join(_Owner, _Owner.id == Provider.owner_id)
            .outerjoin(Claim, Claim.id == Conversation.claim_id)
            .where(Conversation.id.in_(ids))
        )
    }
    unread = _unread(db, ids, user)
    now = clock.utcnow()
    answers = []
    for row in rows:
        fact = facts[row.id]
        receiving = row.receiver_id == user.id
        answers.append(
            {
                "id": row.id,
                "listing_id": row.listing_id,
                "listing_title": fact.Listing.title,
                "claim_id": row.claim_id,
                "role": "receiver" if receiving else "giver",
                "with": (
                    {"name": fact.name or fact.owner_name, "kind": fact.kind}
                    if receiving
                    else {"name": fact.receiver_name, "kind": None}
                ),
                "last_message": row.last_message,
                "last_message_at": row.last_message_at,
                "unread_count": unread.get(row.id, 0),
                "can_send": not fact.blocked and _is_open(fact.Claim, fact.Listing, now),
            }
        )
    return answers


def _unread(db: Session, ids: list[uuid.UUID], user: User) -> dict[uuid.UUID, int]:
    rows = db.execute(
        select(Message.conversation_id, func.count())
        .join(Conversation, Conversation.id == Message.conversation_id)
        .outerjoin(
            ConversationRead,
            and_(
                ConversationRead.conversation_id == Conversation.id,
                ConversationRead.user_id == user.id,
            ),
        )
        .where(
            Message.conversation_id.in_(ids),
            Message.from_giver == (Conversation.receiver_id == user.id),
            or_(ConversationRead.read_at.is_(None), Message.created_at > ConversationRead.read_at),
        )
        .group_by(Message.conversation_id)
    )
    return {row[0]: row[1] for row in rows}


# --- Reading ------------------------------------------------------------------
def _mine(
    db: Session, conversation_id: uuid.UUID, user: User, *, lock: bool = False
) -> Conversation:
    query = select(Conversation).where(Conversation.id == conversation_id)
    if lock:
        query = query.with_for_update(key_share=True)
    conversation = db.scalars(query).first()
    if conversation is None:
        raise AppError("NOT_FOUND")
    if conversation.receiver_id != user.id:
        providers.require_member(db, conversation.provider_id, user)
    return conversation


def read(
    db: Session,
    conversation_id: uuid.UUID,
    user: User,
    after: uuid.UUID | None,
    limit: int,
    cursor: str | None,
) -> dict[str, Any]:
    """Newest first. ``cursor`` goes back in time, ``after`` asks for what is new."""
    conversation = _mine(db, conversation_id, user)
    query = (
        select(Message, _SHOWN_NAME.label("sender_name"))
        .join(User, User.id == Message.sender_id)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.id.desc())
        .limit(limit + 1)
    )
    if after:
        query = query.where(Message.id > after)
    before = decode_cursor(cursor, uuid.UUID)
    if before:
        query = query.where(Message.id < before[0])
    rows = list(db.execute(query).all())
    result: dict[str, Any] = page(rows, limit, lambda row: encode_cursor(row.Message.id))
    shop = _shop_name(db, conversation) if conversation.receiver_id == user.id else None
    result["items"] = [
        _message(row.Message, user, shop if shop and row.Message.from_giver else row.sender_name)
        for row in result["items"]
    ]
    return result


def _shop_name(db: Session, conversation: Conversation) -> str | None:
    return db.get_one(Provider, conversation.provider_id).name


def _message(message: Message, user: User, sender_name: str) -> dict[str, Any]:
    return {
        "id": message.id,
        "client_id": message.client_id,
        "mine": message.sender_id == user.id,
        "sender_name": sender_name,
        "content": message.content,
        "created_at": message.created_at,
    }


def mark_read(db: Session, conversation_id: uuid.UUID, user: User) -> None:
    """Everything visible now. A message being sent at this moment stays unread."""
    conversation = _mine(db, conversation_id, user)
    seen = conversation.last_message_at
    statement = insert(ConversationRead).values(
        conversation_id=conversation_id, user_id=user.id, read_at=seen
    )
    db.execute(
        statement.on_conflict_do_update(
            index_elements=[ConversationRead.conversation_id, ConversationRead.user_id],
            set_={"read_at": func.greatest(ConversationRead.read_at, seen)},
        )
    )
    db.execute(
        update(Notice)
        .where(
            Notice.user_id == user.id,
            Notice.type == "message_new",
            Notice.read_at.is_(None),
            Notice.data["conversation_id"].astext == str(conversation_id),
        )
        .values(read_at=clock.utcnow())
    )
    db.commit()


# --- Writing ------------------------------------------------------------------
def send(db: Session, conversation_id: uuid.UUID, user: User, data: MessageIn) -> dict[str, Any]:
    # One writer at a time, so that ids and times follow the order people will see.
    conversation = _mine(db, conversation_id, user, lock=True)
    from_giver = conversation.receiver_id != user.id
    sent = db.scalars(
        select(Message).where(Message.sender_id == user.id, Message.client_id == data.client_id)
    ).first()
    provider = db.get_one(Provider, conversation.provider_id)
    if sent:
        if sent.conversation_id != conversation_id:
            raise invalid("client_id", "already used in another conversation")
        return _message(sent, user, user.shown_name)
    if _blocked(db, conversation.receiver_id, provider):
        raise AppError("BLOCKED")
    listing = db.get_one(Listing, conversation.listing_id)
    claim = db.get(Claim, conversation.claim_id) if conversation.claim_id else None
    now = clock.utcnow()
    if not _is_open(claim, listing, now):
        raise AppError("CHAT_NOT_OPEN")

    last = db.scalar(
        select(Message.id)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.id.desc())
        .limit(1)
    )
    key = uuid7()
    if last and key <= last:  # another server's clock is ahead of ours
        key = uuid.UUID(int=last.int + 1)
    moment = max(now, conversation.last_message_at + timedelta(microseconds=1))
    message = Message(
        id=key,
        conversation_id=conversation_id,
        client_id=data.client_id,
        sender_id=user.id,
        from_giver=from_giver,
        content=data.content,
        created_at=moment,
    )
    db.add(message)
    conversation.last_message = data.content
    conversation.last_message_at = moment
    name = (provider.name or user.shown_name) if from_giver else user.shown_name
    _tell(db, conversation, listing, from_giver=from_giver, name=name)
    db.commit()
    return _message(message, user, user.shown_name)


def _tell(
    db: Session, conversation: Conversation, listing: Listing, *, from_giver: bool, name: str
) -> None:
    """One notice until they look, however many messages arrive meanwhile."""
    people = [conversation.receiver_id] if from_giver else member_ids(db, conversation.provider_id)
    waiting = set(
        db.scalars(
            select(Notice.user_id).where(
                Notice.user_id.in_(people),
                Notice.type == "message_new",
                Notice.read_at.is_(None),
                Notice.data["conversation_id"].astext == str(conversation.id),
            )
        )
    )
    notify(
        db,
        [person for person in people if person not in waiting],
        "message_new",
        conversation_id=conversation.id,
        listing_id=listing.id,
        title=listing.title,
        name=name,
    )
