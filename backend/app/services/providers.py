"""Businesses, the people who work in them, and everybody's own household provider."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import live
from app.core import clock
from app.core.address import line, street_key
from app.core.config import settings
from app.core.email import email_key
from app.core.errors import AppError, invalid
from app.core.ids import uuid7
from app.core.text import normalize_landline, normalize_phone
from app.geo import Coverage, area_name, coverage, home_public_point, tile_of
from app.models import Listing, Media, Provider, ProviderMember, User
from app.reference import INDIVIDUAL
from app.schemas.catalog import ProviderIn, ProviderPatch
from app.schemas.common import AddressIn
from app.services import media, trust, verification
from app.services.accounts import proven_holder, required_phone
from app.services.notices import member_ids

# --- Who may act --------------------------------------------------------------
_NO_BILLING = {"legal_name": None, "register_no": None, "tax_no": None}


def role_in(db: Session, provider_id: uuid.UUID, user: User) -> str | None:
    return db.scalar(
        select(ProviderMember.role).where(
            ProviderMember.provider_id == provider_id, ProviderMember.user_id == user.id
        )
    )


def require_member(db: Session, provider_id: uuid.UUID, user: User, *, owner: bool = False) -> None:
    role = role_in(db, provider_id, user)
    if role is None or (owner and role != "owner"):
        raise AppError("FORBIDDEN")


def ids_of(db: Session, user: User) -> list[uuid.UUID]:
    return list(
        db.scalars(select(ProviderMember.provider_id).where(ProviderMember.user_id == user.id))
    )


# --- Places -------------------------------------------------------------------
def syrian_point(lat: float, lng: float) -> Coverage:
    found = coverage(lat, lng, settings.supported_countries)
    if not found.supported or found.governorate is None:
        country = found.country
        raise AppError(
            "COUNTRY_NOT_SUPPORTED",
            country_code=country.code if country else None,
            country_name_ar=country.name_ar if country else None,
            country_name_en=country.name_en if country else None,
        )
    return found


def _move(provider: Provider, lat: float, lng: float) -> None:
    provider.lat, provider.lng = lat, lng
    where = place_of(lat, lng, private=provider.kind == INDIVIDUAL)
    provider.governorate, provider.area_ar, provider.area_en = where


def place_of(lat: float, lng: float, *, private: bool) -> tuple[str, str, str]:
    """Governorate and area. A private place is named after its public point, so that the
    name of the area cannot say more than the point does."""
    governorate = syrian_point(lat, lng).governorate
    assert governorate
    area = area_name(*(home_public_point(lat, lng) if private else (lat, lng)), governorate)
    return governorate, area.name_ar, area.name_en


def household(db: Session, user: User, lat: float, lng: float) -> Provider:
    """The caller's own provider, made on first use and moved to where they give now."""
    provider = Provider(owner_id=user.id, kind=INDIVIDUAL)
    _move(provider, lat, lng)
    fresh = {
        "governorate": provider.governorate,
        "area_ar": provider.area_ar,
        "area_en": provider.area_en,
        "lat": lat,
        "lng": lng,
    }
    now = clock.utcnow()
    provider_id = db.scalar(
        insert(Provider)
        .values(
            id=uuid7(),
            owner_id=user.id,
            kind=INDIVIDUAL,
            phone_public=False,
            handovers_count=0,
            checked_at=user.checked_at,
            created_at=now,
            **fresh,
        )
        .on_conflict_do_update(
            index_elements=[Provider.owner_id],
            index_where=Provider.kind == INDIVIDUAL,
            set_=fresh,
        )
        .returning(Provider.id)
    )
    db.execute(
        insert(ProviderMember)
        .values(provider_id=provider_id, user_id=user.id, role="owner", added_at=now)
        .on_conflict_do_nothing()
    )
    return db.get_one(Provider, provider_id, populate_existing=True)


# --- Reading ------------------------------------------------------------------
def get(db: Session, provider_id: uuid.UUID) -> Provider:
    provider = db.get(Provider, provider_id)
    if provider is None:
        raise AppError("NOT_FOUND")
    return provider


def describe(db: Session, provider: Provider, viewer: User) -> dict[str, Any]:
    role = role_in(db, provider.id, viewer)
    home = provider.kind == INDIVIDUAL
    lat, lng = provider.lat, provider.lng
    if home:
        lat, lng = home_public_point(lat, lng)
    photo = db.get(Media, provider.photo_id) if provider.photo_id else None
    may_see_phone = provider.phone_public or role is not None
    inside = role is not None or viewer.role == "admin"
    owner = db.get_one(User, provider.owner_id)
    return {
        "id": provider.id,
        "name": owner.alias if home else provider.name,
        "kind": provider.kind,
        "governorate": provider.governorate,
        "area": {"name_ar": provider.area_ar, "name_en": provider.area_en},
        "address": None if home else provider.address,
        "address_note": None if home else provider.address_note,
        "photo": media.describe(photo) if photo else None,
        "phone": provider.phone if may_see_phone and not home else None,
        "phone_public": provider.phone_public,
        "handovers_count": provider.handovers_count,
        "member_since": provider.created_at,
        "location": {"lat": lat, "lng": lng, "exact": not home},
        "my_role": role,
        "trust": trust.of_provider(provider, owner),
        "verify_by": verification.verify_by(provider) if inside else None,
        "verify_pending": verification.pending(db, provider) if inside else None,
        "pay_to": (provider.pay_to or []) if role is not None and not home else None,
        "billing": (provider.billing or _NO_BILLING) if role is not None and not home else None,
        "chat_open": provider.chat_open if role is not None and not home else None,
    }


# --- Businesses ---------------------------------------------------------------
def business_phone(raw: str) -> str:
    """Shops often have only a landline, which no account can have."""
    phone = normalize_phone(raw) or normalize_landline(raw)
    if phone is None:
        raise invalid("phone", "not a phone number")
    return phone


def _address(address: AddressIn) -> dict[str, str | None]:
    """Many streets have no name on any sign, so something to look out for is enough."""
    if not address.street and not address.landmark:
        raise invalid("address", "a street or a landmark is needed")
    return address.model_dump()


def _stands_at(provider: Provider, address: dict[str, str | None] | None) -> None:
    provider.address = address
    provider.street_key = street_key(address["street"]) if address else None
    if address:
        provider.address_note = line(address)


def create(db: Session, user: User, data: ProviderIn) -> dict[str, Any]:
    provider = Provider(
        owner_id=user.id,
        kind=data.kind,
        name=data.name,
        address_note=data.address_note,
        phone=business_phone(data.phone) if data.phone else None,
        phone_public=data.phone_public,
        photo_id=_photo(db, user, data.photo_media_id),
        handovers_count=0,
        verify_from=clock.utcnow(),
    )
    _stands_at(provider, _address(data.address) if data.address else None)
    _move(provider, data.lat, data.lng)
    db.add(provider)
    db.flush()
    db.add(ProviderMember(provider_id=provider.id, user_id=user.id, role="owner"))
    db.commit()
    return describe(db, provider, user)


def _photo(db: Session, user: User, media_id: uuid.UUID | None) -> uuid.UUID | None:
    if media_id:
        media.check_usable(db, user, [media_id], "photo_media_id")
    return media_id


def edit(db: Session, provider_id: uuid.UUID, user: User, patch: ProviderPatch) -> dict[str, Any]:
    provider = get(db, provider_id)
    require_member(db, provider_id, user, owner=True)
    if provider.kind == INDIVIDUAL:
        raise AppError("FORBIDDEN", "A household follows its listings")
    # Offers before the business, as everywhere else, or a handover could wait for us
    # while we wait for it.
    open_offers = _lock_open_offers(db, provider_id)
    given = patch.model_fields_set
    for field in ("name", "kind", "lat", "lng", "phone_public", "chat_open"):
        if field in given and getattr(patch, field) is None:
            raise invalid(field, "cannot be empty")
    if ("lat" in given) != ("lng" in given):
        raise invalid("lng" if "lat" in given else "lat", "send both or neither")
    address = _address(patch.address) if patch.address else None
    changed = set()
    if address:
        given.discard("address_note")  # the line is made of the parts
    for field in given & {"name", "kind", "address_note", "phone_public"}:
        if getattr(provider, field) != getattr(patch, field):
            changed.add(field)
            setattr(provider, field, getattr(patch, field))
    if "address_note" in changed and address is None:
        _stands_at(provider, None)  # only the line was typed: the parts are out of date
    if "phone" in given:
        provider.phone = business_phone(patch.phone) if patch.phone else None
    if "pay_to" in given:
        provider.pay_to = [account.model_dump() for account in patch.pay_to or []] or None
    if "billing" in given:
        typed = patch.billing.model_dump() if patch.billing else {}
        provider.billing = {key: typed.get(key) or None for key in _NO_BILLING}
    if "photo_media_id" in given and patch.photo_media_id != provider.photo_id:
        provider.photo_id = _photo(db, user, patch.photo_media_id)
    if "chat_open" in given and patch.chat_open is not None:
        provider.chat_open = patch.chat_open
    lost = verification.loses_mark(provider, changed)
    asked = verification.forget_move(db, provider) if lost else None
    if asked and "lat" not in given:
        # Without the mark there is nothing left to protect: it stands where it asked to.
        _move(provider, asked["to"]["lat"], asked["to"]["lng"])
        address = address or asked["address"]
    waits = False
    if patch.lat is not None and patch.lng is not None:
        syrian_point(patch.lat, patch.lng)
        to = (patch.lat, patch.lng)
        waits = not lost and verification.ask_to_move(db, provider, user, to, address)
        if not waits:
            _move(provider, *to)
    if address and not waits:
        _stands_at(provider, address)
    if lost:
        verification.start_again(provider)
    db.flush()
    _update_offers(db, provider, open_offers)
    db.commit()
    if "chat_open" in given:
        live.again(member_ids(db, provider_id))
    if lost:
        verification.catch_up(db, provider)
    return describe(db, provider, user)


def settle(db: Session, provider: Provider, move: dict[str, Any]) -> None:
    """An administrator agreed to the new place of a verified business (contract 19.2)."""
    open_offers = _lock_open_offers(db, provider.id)
    _move(provider, move["to"]["lat"], move["to"]["lng"])
    if move["address"]:
        _stands_at(provider, move["address"])
    db.flush()
    _update_offers(db, provider, open_offers)


def _lock_open_offers(db: Session, provider_id: uuid.UUID) -> Sequence[uuid.UUID]:
    return db.scalars(
        select(Listing.id)
        .where(Listing.provider_id == provider_id, Listing.status.not_in(("withdrawn", "expired")))
        .order_by(Listing.id)
        .with_for_update(key_share=True)
    ).all()


def _update_offers(db: Session, provider: Provider, open_offers: Sequence[uuid.UUID]) -> None:
    """Offers that are still open follow the business; finished ones stay as they were."""
    from app.services.listings import geography

    tile_x, tile_y = tile_of(provider.lat, provider.lng)
    for listing_id in open_offers:
        db.execute(
            update(Listing)
            .where(Listing.id == listing_id)
            .values(
                provider_name=provider.name,
                provider_kind=provider.kind,
                provider_checked=provider.checked_at is not None,
                address=provider.address,
                address_note=provider.address_note,
                governorate=provider.governorate,
                area_ar=provider.area_ar,
                area_en=provider.area_en,
                lat=provider.lat,
                lng=provider.lng,
                public_lat=provider.lat,
                public_lng=provider.lng,
                geo=geography(listing_id, provider.lat, provider.lng),
                tile_x=tile_x,
                tile_y=tile_y,
            )
        )


# --- Staff --------------------------------------------------------------------
def members(db: Session, provider_id: uuid.UUID, user: User) -> list[dict[str, Any]]:
    get(db, provider_id)
    require_member(db, provider_id, user)
    rows = db.execute(
        select(User, ProviderMember)
        .join(ProviderMember, ProviderMember.user_id == User.id)
        .where(ProviderMember.provider_id == provider_id)
        .order_by(ProviderMember.role, ProviderMember.added_at)
    ).all()
    return [_member(row.User, row.ProviderMember) for row in rows]


def _member(user: User, member: ProviderMember) -> dict[str, Any]:
    return {
        "user_id": user.id,
        "first_name": user.shown_name,
        "last_name": "" if user.alias else user.last_name,
        "role": member.role,
        "added_at": member.added_at,
    }


def add_member(
    db: Session, provider_id: uuid.UUID, user: User, *, phone: str | None, email: str | None
) -> dict[str, Any]:
    """Only by what that person has proven: anybody can type somebody else's number."""
    if (phone is None) == (email is None):
        raise invalid("email", "send either email or phone")
    provider = get(db, provider_id)
    require_member(db, provider_id, user, owner=True)
    if provider.kind == INDIVIDUAL:
        raise AppError("FORBIDDEN", "A household has no staff")
    person = (
        proven_holder(db, User.phone, required_phone(phone))
        if phone
        else proven_holder(db, User.email_key, email_key(email or ""))
    )
    if person is None or person.suspended_at:
        raise AppError("NOT_FOUND")
    db.execute(
        insert(ProviderMember)
        .values(provider_id=provider_id, user_id=person.id, role="staff")
        .on_conflict_do_nothing()
    )
    db.commit()
    member = db.get_one(ProviderMember, (provider_id, person.id))
    return _member(person, member)


def remove_member(db: Session, provider_id: uuid.UUID, user: User, member_id: uuid.UUID) -> None:
    get(db, provider_id)
    require_member(db, provider_id, user, owner=True)
    member = db.get(ProviderMember, (provider_id, member_id))
    if member is None:
        raise AppError("NOT_FOUND")
    if member.role == "owner":
        raise AppError("FORBIDDEN", "The owner cannot be removed")
    db.delete(member)
    db.commit()
