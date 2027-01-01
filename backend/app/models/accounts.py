"""People, their sessions, codes, devices, notices and blocks."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import ForeignKey, Index, SmallInteger, String, Text, UniqueConstraint, Uuid, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.core.email import email_key
from app.models.base import At, Base, CreatedAt, Id, one_of
from app.reference import Channel, Locale, UserRole


class User(Base):
    """An account. It counts as active once one channel was proven (``verified_at``)."""

    __tablename__ = "users"
    __table_args__ = (
        # Anybody may type a number or an address; whoever proved it owns it.
        Index(
            "uq_users_phone",
            "phone",
            unique=True,
            postgresql_where=text("phone_verified_at IS NOT NULL"),
        ),
        Index("ix_users_phone", "phone"),
        Index(
            "uq_users_email_key",
            "email_key",
            unique=True,
            postgresql_where=text("email_verified_at IS NOT NULL"),
        ),
        Index("ix_users_email_key", "email_key"),
        Index(
            "ix_users_name",
            # As PostgreSQL spells it back, so that migrations can be compared.
            text("ar_tokens((first_name::text || ' '::text) || last_name::text)"),
            postgresql_using="gin",
        ),
        Index(
            "ix_users_alias",
            text("ar_tokens(alias::text)"),
            postgresql_using="gin",
            postgresql_where=text("alias IS NOT NULL"),
        ),
        one_of("role", UserRole),
        one_of("locale", Locale),
    )

    id: Mapped[Id]
    first_name: Mapped[str] = mapped_column(String(50))
    last_name: Mapped[str] = mapped_column(String(50))
    # What everybody but administrators sees in place of the first name.
    alias: Mapped[str | None] = mapped_column(String(30))
    alias_set_at: Mapped[At | None]
    # Whose name stands on invoices, when it is not the alias: {name, tax_no}.
    bill_to: Mapped[dict[str, str | None] | None] = mapped_column(JSONB(none_as_null=True))
    # May others write first? Who has something reserved with them always may.
    chat_open: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    phone: Mapped[str | None] = mapped_column(String(16))
    email: Mapped[str | None] = mapped_column(String(254))
    # The same for every way to write the address of one mailbox; follows ``email``.
    email_key: Mapped[str | None] = mapped_column(String(254))
    # Who this is at Google, once they signed in that way.
    google_sub: Mapped[str | None] = mapped_column(String(255), unique=True)
    # "!" matches no password: the account has none.
    password_hash: Mapped[str] = mapped_column(String(255))
    locale: Mapped[str] = mapped_column(String(2), default="ar")
    governorate: Mapped[str | None] = mapped_column(String(5))
    role: Mapped[str] = mapped_column(String(10), default="user")
    verified_at: Mapped[At | None]
    phone_verified_at: Mapped[At | None]
    email_verified_at: Mapped[At | None]
    # When an administrator checked who this person is; shown as "verified".
    checked_at: Mapped[At | None]
    suspended_at: Mapped[At | None]
    deleted_at: Mapped[At | None]
    free_paused_until: Mapped[At | None]
    home_claims_paused_until: Mapped[At | None]
    created_at: Mapped[CreatedAt]

    @property
    def shown_name(self) -> str:
        return self.alias or self.first_name

    @validates("email")
    def _follow(self, _: str, address: str | None) -> str | None:
        self.email_key = email_key(address) if address else None
        return address


class AuthSession(Base):
    """One signed-in install. ``number`` is the refresh token that is valid now."""

    __tablename__ = "sessions"

    id: Mapped[Id]
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    number: Mapped[int] = mapped_column(default=1)
    rotated_at: Mapped[At]
    expires_at: Mapped[At] = mapped_column(index=True)
    revoked_at: Mapped[At | None]
    created_at: Mapped[CreatedAt]


class AccountCode(Base):
    """A six-digit code that was sent out. The digits are derived, never stored."""

    __tablename__ = "account_codes"
    __table_args__ = (
        Index("ix_account_codes_user", "user_id", "purpose", "created_at"),
        Index("ix_account_codes_target", "target", "created_at"),
        one_of("channel", Channel),
    )

    id: Mapped[Id]
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    purpose: Mapped[str] = mapped_column(String(10))  # verify | reset
    channel: Mapped[str] = mapped_column(String(10))
    target: Mapped[str] = mapped_column(String(254))
    attempts: Mapped[int] = mapped_column(SmallInteger, default=0)
    created_at: Mapped[CreatedAt]
    expires_at: Mapped[At]
    used_at: Mapped[At | None]


class SignInCode(Base):
    """A code to get in with an address, whether or not an account has it yet."""

    __tablename__ = "sign_in_codes"
    __table_args__ = (Index("ix_sign_in_codes_key", "email_key", "created_at"),)

    id: Mapped[Id]
    email_key: Mapped[str] = mapped_column(String(254))
    target: Mapped[str] = mapped_column(String(254))
    # Keyed hashes: from which network it was asked for, and wrong tries per network.
    network: Mapped[str] = mapped_column(String(80))
    tries: Mapped[dict[str, int]] = mapped_column(JSONB, default=dict)
    created_at: Mapped[CreatedAt]
    expires_at: Mapped[At]
    used_at: Mapped[At | None]


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[Id]
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    platform: Mapped[str] = mapped_column(String(10))
    token: Mapped[str] = mapped_column(String(500), unique=True)
    created_at: Mapped[CreatedAt]


class Notice(Base):
    __tablename__ = "notices"
    __table_args__ = (
        Index("ix_notices_user", "user_id", "id"),
        Index("ix_notices_unread", "user_id", postgresql_where=text("read_at IS NULL")),
    )

    id: Mapped[Id]
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    type: Mapped[str] = mapped_column(String(30))
    data: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[CreatedAt] = mapped_column(index=True)
    read_at: Mapped[At | None]


class Block(Base):
    """``provider_id`` is set when one side of the block acts for that provider."""

    __tablename__ = "blocks"
    __table_args__ = (
        UniqueConstraint(
            "blocker_id", "blocked_id", "provider_id", postgresql_nulls_not_distinct=True
        ),
    )

    id: Mapped[Id]
    blocker_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    blocked_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    provider_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("providers.id"), index=True)
    created_at: Mapped[CreatedAt]


class AuditRow(Base):
    __tablename__ = "audit"
    __table_args__ = (Index("ix_audit_target", "target_type", "target_id"),)

    id: Mapped[Id]
    admin_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    admin_name: Mapped[str] = mapped_column(String(101))
    action: Mapped[str] = mapped_column(String(40))
    target_type: Mapped[str] = mapped_column(String(20))
    target_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[CreatedAt]


__all__ = [
    "AccountCode",
    "AuditRow",
    "AuthSession",
    "Block",
    "Device",
    "Notice",
    "SignInCode",
    "User",
]
