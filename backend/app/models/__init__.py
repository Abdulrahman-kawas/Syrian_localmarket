"""Every table, so that importing this package registers all of them on ``Base``."""

from app.db.base import Base
from app.models.accounts import (
    AccountCode,
    AuditRow,
    AuthSession,
    Block,
    Device,
    Notice,
    SignInCode,
    User,
)
from app.models.alerts import AlertSettings, Follow, ShopNews
from app.models.catalog import (
    DealPair,
    LegacyRow,
    Listing,
    Media,
    MediaFile,
    Provider,
    ProviderMember,
    Verification,
)
from app.models.claims import (
    Claim,
    CustodyEvent,
    HandoverEventRow,
    HandoverPresence,
    PartySnapshot,
    Report,
)
from app.models.invoices import Invoice, InvoicePull
from app.models.market import (
    MarketFact,
    MarketGroup,
    MarketMonth,
    Product,
    ProductName,
    SearchFact,
)
from app.models.messages import Conversation, ConversationRead, Message, Online
from app.models.paid import PaidForward
from app.models.places import GeoStreet
from app.models.platform import Job, RateHits, WorkerBeat
from app.models.shipping import Carrier
from app.models.waits import Wait

__all__ = [
    "AccountCode",
    "AlertSettings",
    "AuditRow",
    "AuthSession",
    "Base",
    "Block",
    "Carrier",
    "Claim",
    "Conversation",
    "ConversationRead",
    "CustodyEvent",
    "DealPair",
    "Device",
    "Follow",
    "GeoStreet",
    "HandoverEventRow",
    "HandoverPresence",
    "Invoice",
    "InvoicePull",
    "Job",
    "LegacyRow",
    "Listing",
    "MarketFact",
    "MarketGroup",
    "MarketMonth",
    "Media",
    "MediaFile",
    "Message",
    "Notice",
    "Online",
    "PaidForward",
    "PartySnapshot",
    "Product",
    "ProductName",
    "Provider",
    "ProviderMember",
    "RateHits",
    "Report",
    "SearchFact",
    "ShopNews",
    "SignInCode",
    "User",
    "Verification",
    "Wait",
    "WorkerBeat",
]
