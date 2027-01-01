"""Two people who do not want to deal with each other. A block works in both directions.

``Block.provider_id`` is set when one side is a business: the customer is kept away from
the shop, not from the person who happened to stand at its counter.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import ColumnElement, Uuid, and_, bindparam, exists, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import live
from app.core import clock
from app.core.errors import AppError, invalid
from app.core.ids import uuid7
from app.models import Block, Claim, Conversation, Provider, ProviderMember, User
from app.reference import INDIVIDUAL


def between(receiver_id: Any, provider_id: Any, owner_id: Any, kind: Any) -> ColumnElement[bool]:
    """Whether a receiver and a provider are kept apart, as a condition for queries."""
    homes = or_(
        and_(Block.blocker_id == receiver_id, Block.blocked_id == owner_id),
        and_(Block.blocked_id == receiver_id, Block.blocker_id == owner_id),
    )
    return exists().where(
        or_(
            and_(
                Block.provider_id == provider_id,
                or_(Block.blocker_id == receiver_id, Block.blocked_id == receiver_id),
            ),
            and_(Block.provider_id.is_(None), kind == INDIVIDUAL, homes),
        )
    )


def _hidden() -> Any:
    me = bindparam("me", type_=Uuid)
    direct = select(Block.provider_id).where(
        or_(Block.blocker_id == me, Block.blocked_id == me),
        Block.provider_id.is_not(None),
        # Staff who turned a customer away still see their own shop.
        ~exists().where(
            ProviderMember.provider_id == Block.provider_id, ProviderMember.user_id == me
        ),
    )
    homes = (
        select(Provider.id)
        .join(
            Block,
            or_(
                (Block.blocker_id == me) & (Block.blocked_id == Provider.owner_id),
                (Block.blocked_id == me) & (Block.blocker_id == Provider.owner_id),
            ),
        )
        .where(Provider.kind == INDIVIDUAL, Block.provider_id.is_(None))
    )
    return direct.union(homes)


_HIDDEN = _hidden()  # asked with every list, so it is put together only once


def hidden_from(db: Session, user: User) -> list[uuid.UUID]:
    """Providers on the other side of a block, whichever side made it."""
    return [value for value in db.scalars(_HIDDEN, {"me": user.id}) if value]


def add(
    db: Session, user: User, claim_id: uuid.UUID | None, conversation_id: uuid.UUID | None
) -> dict[str, Any]:
    from app.services import alerts, waits  # they need this module themselves
    from app.services.notices import member_ids

    if (claim_id is None) == (conversation_id is None):
        raise invalid("claim_id", "send claim_id or conversation_id")
    parties: Any
    if claim_id:
        parties = select(Claim.claimant_id, Claim.provider_id).where(Claim.id == claim_id)
    else:
        parties = select(Conversation.receiver_id, Conversation.provider_id).where(
            Conversation.id == conversation_id
        )
    found = db.execute(parties).first()
    if found is None:
        raise AppError("NOT_FOUND")
    receiver_id, provider_id = found
    provider = db.get_one(Provider, provider_id)
    if receiver_id == user.id:
        blocked = provider.owner_id
    elif db.get(ProviderMember, (provider_id, user.id)):
        blocked = receiver_id
    else:
        raise AppError("FORBIDDEN")
    values = {
        "blocker_id": user.id,
        "blocked_id": blocked,
        "provider_id": None if provider.kind == INDIVIDUAL else provider_id,
    }
    db.execute(
        insert(Block)
        .values(id=uuid7(), created_at=clock.utcnow(), **values)
        .on_conflict_do_nothing()
    )
    waits.forget(db, receiver_id, provider_id)
    alerts.forget(db, receiver_id, provider_id)
    db.commit()
    live.again([receiver_id, *member_ids(db, provider_id)])
    return {"id": db.scalars(select(Block.id).filter_by(**values)).one()}


def mine(db: Session, user: User) -> list[dict[str, Any]]:
    rows = db.execute(
        select(Block, User, Provider.name, Provider.owner_id)
        .join(User, User.id == Block.blocked_id)
        .outerjoin(Provider, Provider.id == Block.provider_id)
        .where(Block.blocker_id == user.id)
        .order_by(Block.id.desc())
    ).all()
    return [
        {
            "id": row.Block.id,
            # A customer who blocked a business knows it by its name, not by its owner's.
            "first_name": row.name if row.owner_id == row.Block.blocked_id else row.User.shown_name,
            "created_at": row.Block.created_at,
        }
        for row in rows
    ]


def remove(db: Session, user: User, block_id: uuid.UUID) -> None:
    block = db.get(Block, block_id)
    if block is None or block.blocker_id != user.id:
        raise AppError("NOT_FOUND")
    db.delete(block)
    db.commit()
