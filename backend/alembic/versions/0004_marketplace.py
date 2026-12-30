"""The marketplace of docs/CONTRACT.md, with the old rows carried over.

The first version sold any kind of goods through sellers and products. This revision
builds the new tables, copies what has a meaning there, and keeps every other old row as
JSON in ``legacy_rows``; password hashes and codes of old accounts are the only values not
kept twice. Each old transaction becomes a claim with one ``legacy`` custody event.

Going back would throw away everything recorded since, so there is no downgrade: restore
a backup instead.

Revision ID: 0004_marketplace
Revises: 0003_platform
Create Date: 2026-12-27
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from alembic import op
from sqlalchemy import Connection, text

revision = "0004_marketplace"
down_revision = "0003_platform"
branch_labels = None
depends_on = None

_OLD_TABLES = (
    "admin_actions",
    "blocks",
    "categories",
    "complaints",
    "conversations",
    "delivery_requests",
    "device_registrations",
    "messages",
    "price_history",
    "product_qr",
    "products",
    "reviews",
    "sellers",
    "subscriptions",
    "transactions",
    "users",
)
# Rows of these have a home in the new schema or carry nothing worth keeping.
_NOT_ARCHIVED = {"users", "blocks", "categories"}
_OLD_TYPES = (
    "admin_action_type",
    "admin_target_type",
    "complaint_status",
    "complaint_target_type",
    "delivery_status",
    "device_platform",
    "expiry_class",
    "product_status",
    "product_type",
    "review_status",
    "review_target_type",
    "seller_type",
    "subscription_tier",
    "transaction_status",
    "user_role",
    "verification_method",
    "verification_status",
)
_CATEGORY = {
    "bakery": "bread",
    "bread": "bread",
    "vegetables": "vegetables",
    "fruits": "fruit",
    "fruit": "fruit",
    "sweets": "sweets",
    "dairy": "dairy_eggs",
    "meat": "meat",
    "fish": "fish",
    "drinks": "drinks",
    "frozen": "frozen",
}
_KIND = {"bakery": "bakery", "sweets": "sweets", "meat": "butcher", "vegetables": "produce"}
_NAMELESS = "مستخدم"  # the first version never asked for a name


def upgrade() -> None:
    db = op.get_bind()
    db.exec_driver_sql("CREATE SCHEMA old_app")
    for table in _OLD_TABLES:
        db.exec_driver_sql(f"ALTER TABLE {table} SET SCHEMA old_app")
    for kind in _OLD_TYPES:
        db.exec_driver_sql(f"ALTER TYPE {kind} SET SCHEMA old_app")
    ddl = Path(__file__).with_name("0004_marketplace.sql").read_text(encoding="utf-8")
    db.exec_driver_sql(ddl.replace("%", "%%"))

    for table in _OLD_TABLES:
        if table not in _NOT_ARCHIVED:
            db.exec_driver_sql(
                "INSERT INTO legacy_rows (source, data)"
                f" SELECT '{table}', to_jsonb(t) FROM old_app.{table} t"
            )
    if db.scalar(text("SELECT count(*) FROM old_app.users")):
        _carry_over(db)
    db.exec_driver_sql("DROP SCHEMA old_app CASCADE")


def downgrade() -> None:
    raise RuntimeError("0004_marketplace cannot be undone. Restore a backup taken before it.")


def _rows(db: Connection, query: str) -> list[dict[str, Any]]:
    return [dict(row) for row in db.execute(text(query)).mappings()]


def _insert(db: Connection, table: str, rows: list[dict[str, Any]]) -> None:
    if rows:
        names = list(rows[0])
        values = ", ".join(f":{name}" for name in names)
        db.execute(text(f"INSERT INTO {table} ({', '.join(names)}) VALUES ({values})"), rows)


def _phone(raw: str | None) -> str | None:
    digits = re.sub(r"[^\d+]", "", raw or "")
    if digits.startswith("00"):
        digits = "+" + digits[2:]
    elif re.fullmatch(r"09\d{8}", digits):
        digits = "+963" + digits[1:]
    elif digits.startswith("963"):
        digits = "+" + digits
    return digits if re.fullmatch(r"\+[1-9]\d{7,14}", digits) else None


def _carry_over(db: Connection) -> None:
    people = _copy_users(db)
    sellers = _copy_sellers(db)
    products = _copy_products(db, sellers)
    _copy_transactions(db, people, sellers, products)
    db.exec_driver_sql(
        "INSERT INTO blocks (id, blocker_id, blocked_id, provider_id, created_at)"
        " SELECT id, blocker_id, blocked_id, NULL, created_at FROM old_app.blocks"
        " ON CONFLICT DO NOTHING"
    )
    db.exec_driver_sql(
        "INSERT INTO reports (id, kind, status, reporter_id, listing_id, note, media_ids,"
        " admin_note, created_at, updated_at)"
        " SELECT c.id, 'other', CASE c.status::text WHEN 'pending' THEN 'open'"
        " WHEN 'reviewed' THEN 'reviewing' ELSE 'resolved' END, c.reporter_id, l.id, c.reason,"
        " '{}', c.admin_notes, c.created_at, c.created_at"
        " FROM old_app.complaints c LEFT JOIN listings l"
        " ON l.id = coalesce(c.listing_id, c.target_id)"
    )


def _copy_users(db: Connection) -> dict[uuid.UUID, dict[str, Any]]:
    """The oldest proven account keeps a number or address that several accounts used."""
    taken: set[str] = set()
    people = []
    for old in _rows(db, "SELECT * FROM old_app.users ORDER BY created_at, id"):
        proven = old["verification_status"] == "verified"
        by_whatsapp = old["verification_method"] == "whatsapp"
        phone = _phone(old["phone"])
        email = (old["email"] or "").strip().lower() or None
        if proven:
            phone = None if phone in taken else phone
            email = None if email in taken else email
            taken |= {value for value in (phone, email) if value}
        people.append(
            {
                "id": old["id"],
                "first_name": _NAMELESS,
                "last_name": "",
                "phone": phone,
                "email": email,
                "password_hash": old["password_hash"],
                "locale": "ar",
                "role": "admin" if old["role"] == "admin" else "user",
                "verified_at": old["created_at"] if proven else None,
                "phone_verified_at": (
                    old["created_at"] if proven and by_whatsapp and phone else None
                ),
                "email_verified_at": (
                    old["created_at"] if proven and not by_whatsapp and email else None
                ),
                "suspended_at": old["updated_at"] if old["is_suspended"] else None,
                "created_at": old["created_at"],
            }
        )
    _insert(db, "users", people)
    return {person["id"]: person for person in people}


def _copy_sellers(db: Connection) -> dict[uuid.UUID, dict[str, Any]]:
    from app.geo import DEFAULT_GOVERNORATE, area_name, governorate_at

    providers = []
    for old in _rows(
        db,
        "SELECT s.*, ST_Y(s.geo_point) AS lat, ST_X(s.geo_point) AS lng, c.slug"
        " FROM old_app.sellers s LEFT JOIN old_app.categories c ON c.id = s.category_id",
    ):
        governorate = governorate_at(old["lat"], old["lng"]) or DEFAULT_GOVERNORATE
        area = area_name(old["lat"], old["lng"], governorate)
        kind = "factory" if old["type"] == "factory" else _KIND.get(old["slug"] or "", "other")
        providers.append(
            {
                "id": old["id"],
                "owner_id": old["user_id"],
                "kind": kind,
                "name": old["shop_name"][:80],
                "governorate": governorate,
                "area_ar": area.name_ar,
                "area_en": area.name_en,
                "lat": old["lat"],
                "lng": old["lng"],
                "address_note": (old["location_description"] or "")[:300] or None,
                "phone_public": False,
                "handovers_count": 0,
                "created_at": old["created_at"],
            }
        )
    _insert(db, "providers", providers)
    _insert(
        db,
        "provider_members",
        [
            {
                "provider_id": p["id"],
                "user_id": p["owner_id"],
                "role": "owner",
                "added_at": p["created_at"],
            }
            for p in providers
        ],
    )
    return {provider["id"]: provider for provider in providers}


def _copy_products(
    db: Connection, sellers: dict[uuid.UUID, dict[str, Any]]
) -> dict[uuid.UUID, dict[str, Any]]:
    """Old offers had no pickup time and no food check, so none of them stays on sale."""
    from app.geo import tile_of

    handed = {
        row["product_id"]: int(row["units"])
        for row in _rows(
            db,
            "SELECT product_id, sum(quantity) AS units FROM old_app.transactions"
            " WHERE status = 'confirmed' GROUP BY product_id",
        )
    }
    listings = []
    for old in _rows(
        db,
        "SELECT p.*, c.slug FROM old_app.products p JOIN old_app.sellers s ON s.id = p.seller_id"
        " LEFT JOIN old_app.categories c ON c.id = s.category_id",
    ):
        seller = sellers[old["seller_id"]]
        price, original = old["discounted_price"], old["original_price"]
        dated = old["expiry_date"] is not None and old["expiry_class"] is not None
        tile_x, tile_y = tile_of(seller["lat"], seller["lng"])
        listings.append(
            {
                "id": old["id"],
                "provider_id": seller["id"],
                "created_by": seller["owner_id"],
                "provider_name": seller["name"],
                "provider_kind": seller["kind"],
                "offer_type": "sale",
                "status": "withdrawn",
                "title": old["title"][:80],
                "category": _CATEGORY.get(old["slug"] or "", "other_food"),
                "description": (old["description"] or "")[:1000] or None,
                "contains": [],
                "media_ids": [],
                "price": price,
                "original_price": original,
                "discount_percent": int((1 - price / original) * 100) if original else 0,
                "qty_total": max(old["quantity"], 0) + handed.get(old["id"], 0),
                "qty_reserved": 0,
                "qty_handed": handed.get(old["id"], 0),
                "expiry_date": old["expiry_date"] if dated else None,
                "expiry_class": old["expiry_class"] if dated else None,
                "pickup_start": old["created_at"],
                "pickup_end": old["created_at"] + timedelta(days=1),
                "pickup_place": "premises",
                "auto_accept": True,
                "silent_count": 0,
                "lat": seller["lat"],
                "lng": seller["lng"],
                "public_lat": seller["lat"],
                "public_lng": seller["lng"],
                "geo": f"SRID=4326;POINT({seller['lng']} {seller['lat']})",
                "governorate": seller["governorate"],
                "area_ar": seller["area_ar"],
                "area_en": seller["area_en"],
                "address_note": seller["address_note"],
                "tile_x": tile_x,
                "tile_y": tile_y,
                "created_at": old["created_at"],
            }
        )
    _insert(db, "listings", listings)
    return {listing["id"]: listing for listing in listings}


def _ts(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _record_no(governorate: str) -> str:
    alphabet = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
    letters = "".join(secrets.choice(alphabet) for _ in range(4))
    return f"{governorate[3:]}-{letters}-{secrets.randbelow(1000):03d}"


def _snapshot(db: Connection, person: dict[str, Any], now: datetime) -> dict[str, str]:
    """Same digest as app.services.custody, frozen here."""
    salt = secrets.token_bytes(16)
    fields = [person["first_name"], person["last_name"], person["phone"], person["email"]]
    text_form = json.dumps(fields, ensure_ascii=False, separators=(",", ":"))
    digest = hmac.new(salt, text_form.encode(), hashlib.sha256).digest()
    row = {
        "id": uuid.uuid4(),
        "user_id": person["id"],
        "first_name": person["first_name"],
        "last_name": person["last_name"],
        "phone": person["phone"],
        "email": person["email"],
        "salt": salt,
        "digest": digest,
        "created_at": now,
    }
    _insert(db, "party_snapshots", [row])
    return {"user_id": str(person["id"]), "party_id": str(row["id"]), "digest": digest.hex()}


def _copy_transactions(
    db: Connection,
    people: dict[uuid.UUID, dict[str, Any]],
    sellers: dict[uuid.UUID, dict[str, Any]],
    products: dict[uuid.UUID, dict[str, Any]],
) -> None:
    now = datetime.now(UTC)
    parties: dict[uuid.UUID, dict[str, str]] = {}
    chain: dict[uuid.UUID, tuple[int, bytes]] = {}
    for old in _rows(db, "SELECT * FROM old_app.transactions ORDER BY scanned_at, id"):
        listing, seller = products[old["product_id"]], sellers[old["seller_id"]]
        giver_id, receiver_id = seller["owner_id"], old["consumer_id"]
        done = old["status"] == "confirmed"
        when = old["confirmed_at"] or old["scanned_at"]
        claim = {
            "id": old["id"],
            "record_no": _record_no(listing["governorate"]),
            "listing_id": listing["id"],
            "provider_id": seller["id"],
            "claimant_id": receiver_id,
            "is_free": False,
            "quantity": max(old["quantity"], 1),
            "total_price": listing["price"] * max(old["quantity"], 1),
            "state": "completed" if done else "expired",
            "created_at": old["scanned_at"],
            "accepted_at": old["scanned_at"],
            "closed_at": when,
            "no_show_excused": False,
            "receiver_phone_shared": False,
            "tap_used": False,
            "type_fails": 0,
            "code_fails": 0,
            "method": "legacy" if done else None,
            "strength": 1 if done else None,
            "by_delegate": False if done else None,
            "occurred_at": when if done else None,
            "completed_at": when if done else None,
            "handed_by": giver_id if done else None,
        }
        _insert(db, "claims", [claim])
        for user_id in (giver_id, receiver_id):
            if user_id not in parties:
                parties[user_id] = _snapshot(db, people[user_id], now)
        seq, previous = chain.get(listing["id"], (0, bytes(32)))
        body = json.dumps(
            {
                "listing_id": str(listing["id"]),
                "seq": seq + 1,
                "event": "legacy",
                "claim_id": str(claim["id"]),
                "record_no": claim["record_no"],
                "provider": {
                    "id": str(seller["id"]),
                    "name": seller["name"],
                    "kind": seller["kind"],
                },
                "actor": None,
                "giver": parties[giver_id],
                "receiver": parties[receiver_id],
                "quantity": claim["quantity"],
                "method": "legacy",
                "strength": 1 if done else None,
                "by_delegate": None,
                "distance_m": None,
                "detail": {"status": str(old["status"])},
                "occurred_at": _ts(when),
                "recorded_at": _ts(now),
            },
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        link = hashlib.sha256(previous + body.encode()).digest()
        chain[listing["id"]] = (seq + 1, link)
        _insert(
            db,
            "custody_events",
            [
                {
                    "listing_id": listing["id"],
                    "seq": seq + 1,
                    "event": "legacy",
                    "claim_id": claim["id"],
                    "provider_id": seller["id"],
                    "giver_id": giver_id,
                    "receiver_id": receiver_id,
                    "occurred_at": when,
                    "recorded_at": now,
                    "body": body,
                    "hash": link,
                }
            ],
        )
    db.exec_driver_sql(
        "UPDATE providers p SET handovers_count = (SELECT count(*) FROM claims c"
        " WHERE c.provider_id = p.id AND c.state = 'completed')"
    )
