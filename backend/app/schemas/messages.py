"""Section 10: messages."""

from __future__ import annotations

import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.core.pages import Page
from app.core.types import Ts
from app.reference import ProviderKind
from app.schemas.common import Out, text


class ConversationIn(BaseModel):
    claim_id: uuid.UUID | None = None
    listing_id: uuid.UUID | None = None
    wait_id: uuid.UUID | None = None


class OtherSide(Out):
    name: str
    kind: ProviderKind | None


class ConversationOut(Out):
    id: uuid.UUID
    listing_id: uuid.UUID
    listing_title: str
    claim_id: uuid.UUID | None
    role: Literal["receiver", "giver"]
    with_: OtherSide = Field(alias="with")
    last_message: str | None
    last_message_at: Ts
    unread_count: int
    can_send: bool
    closed_by: Literal["me", "them"] | None


class MessageIn(BaseModel):
    client_id: uuid.UUID
    content: Annotated[str, text(1, 1000)]


class MessageOut(Out):
    id: uuid.UUID
    client_id: uuid.UUID
    mine: bool
    sender_name: str
    content: str
    created_at: Ts


class Thread(Page[MessageOut]):
    """A page of messages, and how the conversation stands."""

    can_send: bool
    closed_by: Literal["me", "them"] | None
    # The last message the other side has seen. Numbers of messages grow with time.
    read_to: uuid.UUID | None
