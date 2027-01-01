"""Invoices (docs/CONTRACT.md section 27).

The seller issues it, we only write it down: the moment a paid handover is complete, or a
shop says that the money for somebody else's portions has arrived. What is printed is copied
once, so an old sheet never changes. A number is never used again and never missing: what was
disputed or paid back is marked as void and stays.
"""

from __future__ import annotations

import secrets
import uuid
from collections import defaultdict
from collections.abc import Iterable
from decimal import Decimal
from typing import Any

from sqlalchemy import Text, cast, func, or_, select, update
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import settings
from app.core.errors import AppError
from app.core.pages import decode_cursor, encode_cursor, page
from app.geo import GOVERNORATES
from app.invoice.sheet import Paper
from app.models import Carrier, Claim, Invoice, InvoicePull, Listing, PaidForward, Provider, User
from app.reference import INDIVIDUAL
from app.services import providers
from app.services.audit import audit

# No 0 and O, no 1 and I: somebody may have to type it from paper.
_LETTERS = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
CODE_LENGTH = 16
_PULLS_SHOWN = 20


# --- Writing ------------------------------------------------------------------
def for_handover(db: Session, listing: Listing, claim: Claim) -> None:
    """Called where a claim is completed, with its offer locked. A gift has none."""
    if not claim.total_price:
        return
    fee = Decimal(claim.delivery["fee"]) if claim.delivery else Decimal(0)
    goods = claim.total_price - fee
    each = goods / claim.quantity
    usual = listing.original_price
    way = "third" if listing.pickup_place == "third" else "pickup"
    if claim.delivery:
        way = "delivery"
    # Its own fee is between the company and the buyer, and not on this sheet (section 31).
    company = db.get(Carrier, claim.carrier_id) if claim.carrier_id and claim.sent_at else None
    _write(
        db,
        listing.provider_id,
        claim.claimant_id,
        claim.total_price,
        claim_id=claim.id,
        content={
            "lines": [
                {
                    "title": listing.title,
                    "quantity": claim.quantity,
                    "unit": listing.unit_label,
                    "unit_price": str(each),
                    "list_price": str(usual) if usual and each and usual > each else None,
                    "amount": str(goods),
                }
            ],
            "delivery_fee": str(fee) if fee else None,
            "record_no": claim.record_no,
            "at": (claim.occurred_at or clock.utcnow()).isoformat(),
            "way": "shipping" if company else way,
            "company": {"ar": company.name_ar, "en": company.name_en} if company else None,
            "pay": "cash",
            "pay_ref": None,
        },
    )


def for_paid(db: Session, paid: PaidForward) -> None:
    """The shop has the money for portions somebody else will take. Who takes them is not on
    the sheet, and the payer does not learn it here either."""
    assert paid.amount and paid.received_at
    _write(
        db,
        paid.provider_id,
        paid.payer_id,
        paid.amount,
        paid_id=paid.id,
        content={
            "lines": [
                {
                    "title": paid.title,
                    "quantity": paid.quantity,
                    "unit": paid.unit_label,
                    "unit_price": str(paid.amount / paid.quantity),
                    "list_price": None,
                    "amount": str(paid.amount),
                }
            ],
            "delivery_fee": None,
            "record_no": None,
            "at": paid.received_at.isoformat(),
            "way": "for_others",
            "pay": paid.sent_way or "received",
            "pay_ref": paid.sent_ref,
        },
    )


def _write(
    db: Session,
    provider_id: uuid.UUID,
    buyer_id: uuid.UUID,
    total: Decimal,
    content: dict[str, Any],
    **source: uuid.UUID,
) -> None:
    seq = db.execute(
        update(Provider)
        .where(Provider.id == provider_id)
        .values(invoice_seq=Provider.invoice_seq + 1)
        .returning(Provider.invoice_seq)
        .execution_options(synchronize_session=False)
    ).scalar_one()
    provider = db.get_one(Provider, provider_id)
    buyer = db.get_one(User, buyer_id)
    named = buyer.bill_to or {"name": buyer.shown_name, "tax_no": None}
    db.add(
        Invoice(
            provider_id=provider_id,
            buyer_id=buyer_id,
            seq=seq,
            document="receipt" if provider.kind == INDIVIDUAL else "invoice",
            code="".join(secrets.choice(_LETTERS) for _ in range(CODE_LENGTH)),
            total=total,
            content={"seller": _seller(db, provider), "buyer": named, **content},
            issued_at=clock.utcnow(),
            **source,
        )
    )
    db.flush()


def _seller(db: Session, provider: Provider) -> dict[str, Any]:
    """A shop as it stands on the street. A home: its shown name and the quarter, which
    everybody sees on its offers, and nothing else."""
    home = provider.kind == INDIVIDUAL
    region = GOVERNORATES[provider.governorate]
    places = (
        ("ar", "، ", provider.area_ar, region.name_ar),
        ("en", ", ", provider.area_en, region.name_en),
    )
    note = None if home else provider.address_note
    area = {
        lang: comma.join(dict.fromkeys(name for name in names if name not in (note or "")))
        for lang, comma, *names in places
    }
    billing = {} if home else (provider.billing or {})
    shown = db.get_one(User, provider.owner_id).shown_name if home else provider.name
    return {
        "name": billing.get("legal_name") or shown,
        "shop": not home,
        "address_note": note,
        "area": area,
        "phone": provider.phone if provider.phone_public and not home else None,
        "register_no": billing.get("register_no"),
        "tax_no": billing.get("tax_no"),
    }


def void(db: Session, reason: str, **source: uuid.UUID) -> None:
    """The number stays, and the sheet says from now on that it is not good any more."""
    db.execute(
        update(Invoice)
        .filter_by(**source)
        .where(Invoice.voided_at.is_(None))
        .values(voided_at=clock.utcnow(), void_reason=reason)
        .execution_options(synchronize_session=False)
    )


def forget(db: Session, user: User, owned: Iterable[uuid.UUID]) -> None:
    """Somebody deletes their account: their name leaves the sheets, the sums stay."""
    user.bill_to = None
    homes = select(Provider.id).where(Provider.id.in_(list(owned)), Provider.kind == INDIVIDUAL)
    for whose, path, left in (
        (Invoice.buyer_id == user.id, ["buyer"], {"name": "—", "tax_no": None}),
        (Invoice.provider_id.in_(homes), ["seller", "name"], "—"),
    ):
        nameless = func.jsonb_set(Invoice.content, cast(path, ARRAY(Text)), cast(left, JSONB))
        db.execute(
            update(Invoice)
            .where(whose)
            .values(content=nameless)
            .execution_options(synchronize_session=False)
        )


# --- Looking ------------------------------------------------------------------
def number(seq: int) -> str:
    return f"{seq:06}"


def refs(db: Session, column: Any, ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]:
    """What a reservation or a payment says about its invoice."""
    if not ids:
        return {}
    rows = db.execute(
        select(column, Invoice.id, Invoice.seq, Invoice.document, Invoice.voided_at).where(
            column.in_(ids)
        )
    )
    return {
        row[0]: {
            "id": row.id,
            "number": number(row.seq),
            "document": row.document,
            "voided": row.voided_at is not None,
        }
        for row in rows
    }


def search(
    db: Session,
    user: User,
    side: str,
    provider_id: uuid.UUID | None,
    limit: int,
    cursor: str | None,
) -> dict[str, Any]:
    if side == "buyer":
        mine = Invoice.buyer_id == user.id
    elif provider_id:
        providers.require_member(db, provider_id, user)
        mine = Invoice.provider_id == provider_id
    else:
        mine = Invoice.provider_id.in_(providers.ids_of(db, user))
    return _page(db, [mine], limit, cursor, side=side)


def _page(
    db: Session, conditions: list[Any], limit: int, cursor: str | None, *, side: str
) -> dict[str, Any]:
    after = decode_cursor(cursor, uuid.UUID)
    if after:
        conditions.append(Invoice.id < after[0])
    found = db.scalars(
        select(Invoice).where(*conditions).order_by(Invoice.id.desc()).limit(limit + 1)
    ).all()
    result = page(found, limit, lambda last: encode_cursor(last.id))
    result["items"] = views(db, result["items"], side)
    return result


def _mine(db: Session, invoice_id: uuid.UUID, user: User) -> tuple[Invoice, str]:
    """The invoice and which side is asking. For others not even that it exists."""
    invoice = db.get(Invoice, invoice_id)
    if invoice is not None:
        if invoice.buyer_id == user.id:
            return invoice, "buyer"
        if providers.role_in(db, invoice.provider_id, user) is not None:
            return invoice, "seller"
    raise AppError("NOT_FOUND")


def view(db: Session, invoice_id: uuid.UUID, user: User) -> dict[str, Any]:
    invoice, side = _mine(db, invoice_id, user)
    return views(db, [invoice], side)[0]


def views(db: Session, invoices: list[Invoice], side: str) -> list[dict[str, Any]]:
    if not invoices:
        return []
    ids = [one.id for one in invoices]
    sellers = {
        row.id: row
        for row in db.scalars(
            select(Provider).where(Provider.id.in_({one.provider_id for one in invoices}))
        )
    }
    place = func.row_number().over(
        partition_by=InvoicePull.invoice_id, order_by=InvoicePull.id.desc()
    )
    counted = (
        select(
            InvoicePull,
            place.label("place"),
            func.count().over(partition_by=InvoicePull.invoice_id).label("count"),
        )
        .where(InvoicePull.invoice_id.in_(ids))
        .subquery()
    )
    pulls: dict[uuid.UUID, list[Any]] = defaultdict(list)
    for row in db.execute(
        select(counted, User)
        .join(User, User.id == counted.c.user_id)
        .where(counted.c.place <= _PULLS_SHOWN)
        .order_by(counted.c.id.desc())
    ):
        pulls[row.invoice_id].append(row)
    return [_view(one, sellers[one.provider_id], pulls[one.id], side) for one in invoices]


def _view(invoice: Invoice, provider: Provider, pulls: list[Any], side: str) -> dict[str, Any]:
    content = invoice.content
    line = content["lines"][0]
    seller = content["seller"]["name"]

    def who(row: Any) -> str:
        """The buyer hears that the shop took it out, the shop hears which of its people."""
        if row.side == "buyer":
            return str(content["buyer"]["name"])
        if side == "buyer" or provider.kind == INDIVIDUAL:
            return str(seller)
        person: User = row.User
        return person.alias or f"{person.first_name} {person.last_name}".strip()

    return {
        "id": invoice.id,
        "side": side,
        "document": invoice.document,
        "number": number(invoice.seq),
        "source": "paid" if invoice.paid_id else "handover",
        "claim_id": invoice.claim_id,
        "paid_id": invoice.paid_id,
        "seller": {"id": provider.id, "kind": provider.kind, "name": seller},
        "buyer_name": content["buyer"]["name"],
        "title": line["title"],
        "quantity": line["quantity"],
        "unit_label": line["unit"],
        "total": invoice.total,
        "currency": "SYP",
        "issued_at": invoice.issued_at,
        "voided_at": invoice.voided_at,
        "void_reason": invoice.void_reason,
        "code": invoice.code,
        "pulls_count": pulls[0].count if pulls else 0,
        "pulls": [
            {"side": row.side, "name": who(row), "lang": row.lang, "at": row.created_at}
            for row in pulls
        ],
    }


def check(db: Session, code: str) -> dict[str, Any]:
    """Whoever holds the sheet asks whether we wrote it. Typed with or without spaces."""
    plain = "".join(code.split()).replace("-", "").upper()
    invoice = db.scalars(select(Invoice).where(Invoice.code == plain)).first()
    if invoice is None:
        raise AppError("NOT_FOUND")
    return {
        "document": invoice.document,
        "number": number(invoice.seq),
        "seller_name": invoice.content["seller"]["name"],
        "total": invoice.total,
        "currency": "SYP",
        "issued_at": invoice.issued_at,
        "voided_at": invoice.voided_at,
        "void_reason": invoice.void_reason,
    }


# --- Taking it out ------------------------------------------------------------
def pull(
    db: Session, invoice_id: uuid.UUID, user: User, lang: str, host: str
) -> tuple[dict[str, Any], Paper]:
    """Writes down who takes it out, and gives what has to be drawn. Once this is saved it
    counts, also if the line breaks before the file has arrived."""
    invoice, side = _mine(db, invoice_id, user)
    db.add(InvoicePull(invoice_id=invoice.id, user_id=user.id, side=side, lang=lang))
    db.commit()
    return invoice.content, Paper(
        document=invoice.document,
        number=number(invoice.seq),
        code=invoice.code,
        link=f"{_site(host)}/offers.html#receipt={invoice.code}",
        total=invoice.total,
        issued_at=invoice.issued_at,
        voided_at=invoice.voided_at,
        void_reason=invoice.void_reason,
    )


def _site(host: str) -> str:
    """The website's address. Without the setting: where this API is, which is right when
    both are one server, as in the trial."""
    if settings.site_url:
        return settings.site_url.rstrip("/")
    local = host.split(":")[0] in ("localhost", "127.0.0.1", "testserver")
    return f"{'http' if local else 'https'}://{host}"


# --- For administrators ---------------------------------------------------------
def for_admin(db: Session, admin: User, q: str, limit: int, cursor: str | None) -> dict[str, Any]:
    """By the code on the sheet, the handover record or the name of the shop."""
    conditions: list[Any] = []
    asked = q.strip()
    if asked:
        code = asked.replace(" ", "").upper()
        conditions.append(
            or_(
                Invoice.code == code,
                Invoice.claim_id.in_(select(Claim.id).where(Claim.record_no == code)),
                Invoice.provider_id.in_(
                    select(Provider.id).where(Provider.name.icontains(asked, autoescape=True))
                ),
            )
        )
    audit(db, admin, "invoices_read", "invoice", note=asked or None)
    found = _page(db, conditions, limit, cursor, side="admin")
    db.commit()
    return found


__all__ = [
    "check",
    "for_admin",
    "for_handover",
    "for_paid",
    "forget",
    "number",
    "pull",
    "refs",
    "search",
    "view",
    "void",
]
