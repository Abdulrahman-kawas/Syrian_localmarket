"""Every table, so that importing this package registers all of them on ``Base``."""

from app.db.base import Base
from app.models.accounts import (
    AccountCode,
    AuditRow,
    AuthSession,
    Block,
    Device,
    Notice,
    User,
)
from app.models.catalog import LegacyRow, Listing, Media, Provider, ProviderMember
from app.models.claims import (
    Claim,
    CustodyEvent,
    HandoverEventRow,
    HandoverPresence,
    PartySnapshot,
    Report,
)
from app.models.messages import Conversation, ConversationRead, Message
from app.models.platform import Job, RateHits, WorkerBeat

__all__ = [
    "AccountCode",
    "AuditRow",
    "AuthSession",
    "Base",
    "Block",
    "Claim",
    "Conversation",
    "ConversationRead",
    "CustodyEvent",
    "Device",
    "HandoverEventRow",
    "HandoverPresence",
    "Job",
    "LegacyRow",
    "Listing",
    "Media",
    "Message",
    "Notice",
    "PartySnapshot",
    "Provider",
    "ProviderMember",
    "RateHits",
    "Report",
    "User",
    "WorkerBeat",
]
