"""The fixed lists of the product: docs/CONTRACT.md section 2, in its order."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal, get_args

OfferType = Literal["sale", "free"]
ListingStatus = Literal[
    "active", "reserved", "sold_out", "paused", "expired", "frozen", "hidden", "withdrawn"
]
ClaimState = Literal["awaiting_giver", "reserved", "completed", "cancelled", "expired"]
EndReason = Literal[
    "receiver_cancelled",
    "giver_cancelled",
    "giver_declined",
    "giver_silent",
    "receiver_no_show",
    "giver_absent",
    "listing_withdrawn",
    "safety_freeze",
    "admin_cancelled",
    "displaced_by_proof",
    # With a shipping company (section 31): never given to it, or brought back.
    "not_sent",
    "returned",
]
ProofMethod = Literal["qr", "live_tap", "live_type", "pickup_code", "attest", "legacy"]
# ``third``: somebody else keeps it and hands it over (section 25).
PickupPlace = Literal["premises", "door", "landmark", "third"]
ExpiryClass = Literal["best_before", "use_by"]
Contains = Literal[
    "gluten", "milk", "egg", "nuts", "peanut", "sesame", "soy", "fish", "shellfish", "meat"
]
MemberRole = Literal["owner", "staff"]
UserRole = Literal["user", "admin"]
Locale = Literal["ar", "en"]
ReportKind = Literal[
    "ill",
    "smell",
    "mould",
    "not_as_described",
    "not_food",
    "wrong_person",
    "behaviour",
    "other",
    "fake_business",
    "disputed_handover",
    "giver_absent_repeat",
    "late_proof_conflict",
    "complaint",
    "idea",
]
ReportStatus = Literal["open", "reviewing", "resolved", "dismissed"]
SyncResult = Literal["completed", "already_completed", "downgraded", "conflict", "rejected"]
TilesState = Literal["receiver_absent", "syncing", "ready", "disabled"]
NoticeType = Literal[
    "claim_new",
    "claim_awaiting",
    "claim_accepted",
    "claim_declined",
    "claim_lapsed",
    "claim_cancelled",
    "claim_expired",
    "handover_done",
    "attest_needs_confirm",
    "handover_disputed",
    "giver_absent",
    "listing_paused",
    "listing_frozen",
    "food_hold",
    "food_warning",
    "food_clear",
    "phone_moved",
    "message_new",
    "verification_result",
    "verify_reminder",
    "paid_shop",
    "paid_payer",
    "wait_new",
    "turn_ready",
    "turn_over",
    "shop_news",
    "shipping",
]
# Portions somebody pays for and somebody else takes (contract, section 23).
PaidState = Literal["asked", "agreed", "sent", "received", "closed"]
PaidEnd = Literal["declined", "cancelled", "lapsed", "returned"]
PayService = Literal["sham_cash", "bank", "other"]
PayWay = Literal["hand", "sham_cash", "bank", "other"]
# A shop writes an invoice, a home a receipt.
InvoiceType = Literal["invoice", "receipt"]
InvoiceSide = Literal["seller", "buyer", "admin"]
VoidReason = Literal["disputed", "returned"]
VerificationState = Literal["pending", "verified", "rejected"]
NameState = Literal["new", "linked", "ignored"]
Badge = Literal["new", "active", "trusted"]
ExportGroup = Literal["product", "category", "area", "day"]
CustodyEventName = Literal[
    "published",
    "claimed",
    "accepted",
    "declined",
    "address_released",
    "phone_shared",
    "cancelled",
    "expired",
    "proof_failed",
    "handed_over",
    "attested",
    "confirmed",
    "disputed",
    "giver_absent",
    "reported",
    "frozen",
    "unfrozen",
    "takers_notified",
    "displaced",
    "late_proof_conflict",
    "withdrawn",
    "shipping_changed",
    "shipped",
    "returned",
    "legacy",
]
ProviderKind = Literal[
    "individual",
    "restaurant",
    "cafe",
    "bakery",
    "sweets",
    "grocery",
    "supermarket",
    "butcher",
    "produce",
    "wholesaler",
    "warehouse",
    "factory",
    "farm",
    "company",
    "hotel",
    "event_hall",
    "charity",
    "other",
]
CategorySlug = Literal[
    "bread",
    "vegetables",
    "fruit",
    "cooked",
    "sweets",
    "dairy_eggs",
    "meat",
    "fish",
    "pantry",
    "packaged",
    "frozen",
    "drinks",
    "snacks",
    "mixed_box",
    "other_food",
]
GovernorateCode = Literal[
    "SY-DI",
    "SY-RD",
    "SY-HL",
    "SY-HI",
    "SY-HM",
    "SY-LA",
    "SY-TA",
    "SY-ID",
    "SY-RA",
    "SY-DY",
    "SY-HA",
    "SY-DR",
    "SY-SU",
    "SY-QU",
]
Channel = Literal["email", "whatsapp"]

LIVE_STATES = ("awaiting_giver", "reserved")
INDIVIDUAL = "individual"


@dataclass(frozen=True)
class Category:
    slug: str
    name_ar: str
    name_en: str
    price_hint_max: Decimal


CATEGORIES = tuple(
    Category(slug, ar, en, Decimal(hint))
    for slug, ar, en, hint in (
        ("bread", "خبز ومعجنات", "Bread & pastries", "500.00"),
        ("vegetables", "خضرة", "Vegetables", "1000.00"),
        ("fruit", "فواكه", "Fruit", "1000.00"),
        ("cooked", "طبخ ووجبات", "Cooked meals", "2000.00"),
        ("sweets", "حلويات", "Sweets", "2000.00"),
        ("dairy_eggs", "ألبان وأجبان وبيض", "Dairy & eggs", "1500.00"),
        ("meat", "لحوم وفروج", "Meat & poultry", "3000.00"),
        ("fish", "سمك", "Fish", "3000.00"),
        ("pantry", "مونة وبقوليات", "Pantry & pulses", "2000.00"),
        ("packaged", "معلبات ومغلفات", "Canned & packaged", "2000.00"),
        ("frozen", "مجمدات", "Frozen", "2000.00"),
        ("drinks", "مشروبات", "Drinks", "1000.00"),
        ("snacks", "موالح وتسالي", "Nuts & snacks", "1500.00"),
        ("mixed_box", "سلة منوعة", "Mixed box", "5000.00"),
        ("other_food", "أكل تاني", "Other food", "5000.00"),
    )
)
assert tuple(c.slug for c in CATEGORIES) == get_args(CategorySlug)


def values(kind: object) -> tuple[str, ...]:
    """The members of one of the lists above."""
    return get_args(kind)
