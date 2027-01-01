"""One conversation per listing and receiver."""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import At, Base, CreatedAt, Id


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (
        UniqueConstraint("listing_id", "receiver_id"),
        Index("ix_conversations_receiver", "receiver_id", text("last_message_at DESC")),
        Index("ix_conversations_provider", "provider_id", text("last_message_at DESC")),
    )

    id: Mapped[Id]
    listing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("listings.id"))
    provider_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("providers.id"))
    receiver_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    claim_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("claims.id"), index=True)
    last_message: Mapped[str | None] = mapped_column(String(1000))
    last_message_at: Mapped[At]
    created_at: Mapped[CreatedAt]


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        Index("ix_messages_conversation", "conversation_id", text("id DESC")),
        UniqueConstraint("sender_id", "client_id"),
    )

    id: Mapped[Id]
    conversation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("conversations.id"))
    client_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    sender_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    from_giver: Mapped[bool]
    content: Mapped[str] = mapped_column(String(1000))
    created_at: Mapped[CreatedAt]


class ConversationRead(Base):
    """How far one person has read; staff of a business each have their own mark."""

    __tablename__ = "conversation_reads"

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True, index=True)
    read_at: Mapped[At]


class Online(Base):
    """Who has a live line to which server. Not written to the log of the database, and
    empty after a crash: everybody is written down anew within half a minute."""

    __tablename__ = "online"
    __table_args__ = (Index("ix_online_server", "server"), {"prefixes": ["UNLOGGED"]})

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    server: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    until: Mapped[At]
