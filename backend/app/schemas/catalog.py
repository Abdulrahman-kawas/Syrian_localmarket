"""Sections 3, 4 and 6: reference data, providers, listings, map."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    create_model,
    field_validator,
    model_validator,
)

from app.core.address import line
from app.core.pages import Page
from app.core.text import is_card_number
from app.core.types import Money, MoneyIn, Ts, TsIn
from app.reference import (
    CategorySlug,
    ClaimState,
    Contains,
    ExpiryClass,
    GovernorateCode,
    ListingStatus,
    MemberRole,
    OfferType,
    PayService,
    PickupPlace,
    ProviderKind,
)
from app.schemas.common import (
    Address,
    AddressIn,
    Area,
    DeliveryOffer,
    DeliveryOut,
    Image,
    Keeper,
    KeeperIn,
    Latitude,
    Longitude,
    Out,
    Point,
    ProviderRef,
    PublicPoint,
    Trust,
    text,
)
from app.schemas.invoices import Billing, BillingIn
from app.schemas.shipping import CarrierOut

AddressNote = Annotated[str, text(1, 300)]
PhoneText = Annotated[str, text(6, 40)]


# --- Reference data -----------------------------------------------------------
class GovernorateOut(Out):
    code: str
    name_ar: str
    name_en: str
    center: Point
    bbox: tuple[float, float, float, float]
    active_count: int


class CategoryOut(Out):
    slug: str
    name_ar: str
    name_en: str
    price_hint_max: Money


class CoverageOut(Out):
    supported: bool
    country_code: str | None
    country_name_ar: str | None
    country_name_en: str | None
    governorate: str | None


class PlaceOut(Out):
    id: uuid.UUID
    name_ar: str
    name_en: str
    governorate: str
    lat: float
    lng: float


# --- Providers ----------------------------------------------------------------
class PayAccount(Out):
    service: PayService
    label: str | None
    account: str
    holder: str | None


class PayAccountIn(BaseModel):
    """An account a shop is paid to. Never a card number: who knows one can pay with it."""

    service: PayService
    label: Annotated[str, text(0, 60)] | None = None
    account: Annotated[str, text(4, 60)]
    holder: Annotated[str, text(0, 80)] | None = None

    @field_validator("account")
    @classmethod
    def _no_card(cls, account: str) -> str:
        if is_card_number(account):
            raise ValueError("this is the number of a card, not of an account")
        return account


class ProviderOut(Out):
    id: uuid.UUID
    name: str | None
    kind: ProviderKind
    governorate: str
    area: Area
    address: Address | None
    address_note: str | None
    photo: Image | None
    phone: str | None
    phone_public: bool
    handovers_count: int
    member_since: Ts
    location: PublicPoint
    my_role: MemberRole | None
    trust: Trust
    # For its members and administrators; null for everybody else.
    verify_by: Ts | None
    verify_pending: bool | None
    # For its members; null for everybody else.
    pay_to: list[PayAccount] | None
    billing: Billing | None
    chat_open: bool | None


BusinessKind = Literal[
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


class ProviderIn(BaseModel):
    name: Annotated[str, text(2, 80)]
    kind: BusinessKind
    lat: Latitude
    lng: Longitude
    address: AddressIn | None = None
    # From older clients; written by the server when the parts are there.
    address_note: AddressNote | None = None
    phone: PhoneText | None = None
    phone_public: bool = True
    photo_media_id: uuid.UUID | None = None


class ProviderPatch(BaseModel):
    name: Annotated[str, text(2, 80)] | None = None
    kind: BusinessKind | None = None
    lat: Latitude | None = None
    lng: Longitude | None = None
    address: AddressIn | None = None
    # From older clients; written by the server when the parts are there.
    address_note: AddressNote | None = None
    phone: PhoneText | None = None
    phone_public: bool | None = None
    photo_media_id: uuid.UUID | None = None
    pay_to: list[PayAccountIn] | None = Field(default=None, max_length=4)
    billing: BillingIn | None = None
    chat_open: bool | None = None


class MemberIn(BaseModel):
    """One of the two, proven by the person it belongs to."""

    phone: PhoneText | None = None
    email: EmailStr | None = None


class MemberOut(Out):
    user_id: uuid.UUID
    first_name: str
    last_name: str
    role: MemberRole
    added_at: Ts


# --- Listings -----------------------------------------------------------------
class CardProvider(ProviderRef):
    verified: bool
    deals: int


class Teaser(Out):
    """What a visitor sees of an offer (contract 18.2). No price, no giver, no place."""

    id: uuid.UUID
    offer_type: OfferType
    title: str
    category: CategorySlug
    image: Image | None
    governorate: GovernorateCode
    area: Area
    discount_percent: int | None
    expiry_date: date | None
    expiry_class: ExpiryClass | None
    pickup_end: Ts
    delivers: bool
    ships: bool


class Teasers(Out):
    items: list[Teaser]
    total: int
    capped: bool


class GovernorateTotals(Out):
    governorate: GovernorateCode
    offers: int
    free: int


class TeaserMap(Out):
    items: list[GovernorateTotals]
    total: int


class Card(Out):
    id: uuid.UUID
    offer_type: OfferType
    status: ListingStatus
    title: str
    category: CategorySlug
    product_id: uuid.UUID | None
    image: Image | None
    provider: CardProvider
    area: Area
    street: str | None  # of a shop; a home's comes with the reservation
    governorate: str
    price: Money | None
    original_price: Money | None
    discount_percent: int | None
    currency: Literal["SYP"]
    unit_label: str | None
    quantity_available: int
    quantity_total: int
    feeds_people: int | None
    expiry_date: date | None
    expiry_class: ExpiryClass | None
    pickup_start: Ts
    pickup_end: Ts
    distance_m: int | None
    location_exact: bool
    within_radius: bool | None
    delivers: bool
    ships: bool
    paid_forward: bool


class OwnerCard(Card):
    quantity_reserved: int
    quantity_handed: int
    live_claims: int
    # In line for it (section 24).
    waiting: int


class MyClaim(Out):
    id: uuid.UUID
    state: ClaimState


class ClaimBlock(Out):
    code: str
    until: Ts | None


class Line(Out):
    """Who waits for an offer that is reserved (section 24)."""

    waiting: int
    place: int | None
    until: Ts | None
    can_join: bool


class Waiting(Out):
    listing: Card
    line: Line


class WaitingList(Out):
    items: list[Waiting]


class InLine(Out):
    """Somebody who waits, as the giver sees them."""

    id: uuid.UUID
    place: int
    first_name: str
    since: Ts
    trust: Trust
    conversation_id: uuid.UUID | None
    can_write: bool


class InLineList(Out):
    items: list[InLine]


class MyKeeper(Keeper):
    """Only for the giver: ``link`` opens the page on which the keeper hands over."""

    link: str


class ListingOut(Card):
    description: str | None
    storage_note: str | None
    contains: list[Contains]
    cooked_at: Ts | None
    images: list[Image]
    location: PublicPoint
    pickup_place: PickupPlace
    keeper: MyKeeper | None
    contact_phone: str | None
    address: Address | None
    address_note: str | None
    phone: str | None
    delivery: DeliveryOut | None
    # The companies that can take it today, and for the giver what they chose.
    carriers: list[CarrierOut]
    carrier_ids: list[uuid.UUID] | None
    hold_minutes: int | None
    max_per_person: int | None
    created_at: Ts
    trust: Trust
    is_mine: bool
    auto_accept: bool
    my_claim: MyClaim | None
    claim_block: ClaimBlock | None
    line: Line | None


class ListingFields(BaseModel):
    """What may also be edited later. ``None`` in an edit clears an optional field."""

    model_config = ConfigDict(str_strip_whitespace=True)

    title: Annotated[str, text(2, 80)]
    category: CategorySlug
    product_id: uuid.UUID | None = None
    description: Annotated[str, text(0, 1000)] | None = None
    storage_note: Annotated[str, text(0, 300)] | None = None
    contains: list[Contains] = Field(default_factory=list, max_length=10)
    cooked_at: TsIn | None = None
    media_ids: list[uuid.UUID] = Field(default_factory=list, max_length=5)
    price: MoneyIn | None = None
    original_price: MoneyIn | None = None
    quantity: int = Field(ge=1, le=60_000)
    unit_label: Annotated[str, text(0, 30)] | None = None
    feeds_people: int | None = Field(default=None, ge=1, le=50)
    max_per_person: int | None = Field(default=None, ge=1, le=60_000)
    expiry_date: date | None = None
    expiry_class: ExpiryClass | None = None
    pickup_start: TsIn
    pickup_end: TsIn
    hold_minutes: int | None = Field(default=None, ge=30, le=180)
    lat: Latitude | None = None
    lng: Longitude | None = None
    address: AddressIn | None = None
    address_note: Annotated[str, text(0, 300)] | None = None
    pickup_place: Literal["door", "landmark", "third"] | None = None
    keeper: KeeperIn | None = None
    # Only whoever has a reservation sees it.
    contact_phone: Annotated[str, text(0, 30)] | None = None
    auto_accept: bool = False
    delivery: DeliveryOffer | None = None
    carriers: list[uuid.UUID] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def _one_line(self) -> ListingFields:
        if self.address:
            self.address_note = line(self.address.model_dump())
        return self


class ListingInput(ListingFields):
    provider_id: uuid.UUID | None = None
    offer_type: OfferType


class _StatusPatch(BaseModel):
    status: Literal["active", "paused"] | None = None


# Any subset of ListingFields. The service merges it with the stored listing and checks
# the result as a whole, because most rules concern several fields together.
ListingPatch: Any = create_model(
    "ListingPatch",
    __base__=_StatusPatch,
    **{name: (field.annotation | None, None) for name, field in ListingFields.model_fields.items()},  # type: ignore[call-overload, operator]
)


class DraftOut(Out):
    """Words read from a picture. ``None`` where the machine had nothing to say."""

    found: bool
    title: str | None
    category: CategorySlug | None
    description: str | None


class StockIn(BaseModel):
    quantity_available: int = Field(ge=0, le=60_000)


class ListingReportIn(BaseModel):
    kind: Literal["not_food", "not_as_described", "behaviour", "fake_business", "other"]
    note: Annotated[str, text(0, 1000)] | None = None


class FeedSummary(Out):
    count: int
    capped: bool
    closing_soon: int


class Feed(Page[Card]):
    summary: FeedSummary | None


# --- Map ----------------------------------------------------------------------
class MapPlace(Out):
    key: str
    kind: Literal["provider", "home_area"]
    lat: float
    lng: float
    exact: bool
    name: str | None
    verified: bool
    provider_kind: ProviderKind
    listing_count: int
    free_count: int
    from_price: Money | None
    listing_ids: list[uuid.UUID]


class Cluster(Out):
    lat: float
    lng: float
    count: int
    free_count: int
    bbox: tuple[float, float, float, float]


class MapResponse(Out):
    mode: Literal["places", "clusters"]
    places: list[MapPlace]
    clusters: list[Cluster]
