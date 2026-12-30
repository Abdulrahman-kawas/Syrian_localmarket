"""The fixed list of products, and the names people type (contract 14.4).

A title is kept as it was typed. The worker counts every published one once in
``product_names``; an administrator turns the frequent ones into products; from then on the
worker writes that product on every offer with that name, old and new.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from typing import Any

from sqlalchemy import func, or_, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.arabic import phrase
from app.core.errors import AppError, invalid
from app.core.ids import uuid7
from app.core.pages import decode_cursor, encode_cursor, page
from app.core.text import without_long_numbers
from app.models import Listing, Product, ProductName, User
from app.schemas.products import ProductIn, ProductPatch
from app.services.audit import audit
from app.services.feed import matches

MAX_SIMILAR = 3
_ALIKE = 0.25
_KEY_LENGTH = 200
BATCH = 500
# Only one worker at a time counts names or carries products over.
_ONE_WORKER = text("SELECT pg_try_advisory_xact_lock(7420615002)")


def describe(row: Product) -> dict[str, Any]:
    return {
        "id": row.id,
        "name_ar": row.name_ar,
        "name_en": row.name_en,
        "category": row.category,
        "unit_label": row.unit_label,
    }


def _key(name: str) -> str:
    return phrase(name)[:_KEY_LENGTH]


# --- For everybody ------------------------------------------------------------
def suggest(db: Session, q: str | None, category: str | None, limit: int) -> list[dict[str, Any]]:
    uses = (
        select(func.coalesce(func.sum(ProductName.uses), 0))
        .where(ProductName.product_id == Product.id)
        .correlate(Product)
        .scalar_subquery()
    )
    query = select(Product).where(Product.active)
    if category:
        query = query.where(Product.category == category)
    if q:
        start = _key(q)
        begins = or_(
            Product.key_ar.startswith(start, autoescape=True),
            Product.key_en.startswith(start, autoescape=True),
        )
        names = func.ar_tokens(Product.name_ar + " " + Product.name_en)
        query = query.where(matches(names, q)).order_by(begins.desc())
    rows = db.scalars(query.order_by(uses.desc(), Product.id).limit(limit))
    return [describe(row) for row in rows]


def check_choice(db: Session, product_id: uuid.UUID | None) -> None:
    if product_id is None:
        return
    product = db.get(Product, product_id)
    if product is None or not product.active:
        raise invalid("product_id", "not on the list")


def renamed(db: Session, listing: Listing) -> None:
    """The title or category of an offer changed: the worker counts it anew."""
    if listing.name_id:
        db.flush()
        others = db.scalar(
            select(Listing.id)
            .where(
                Listing.name_id == listing.name_id,
                Listing.provider_id == listing.provider_id,
                Listing.id != listing.id,
            )
            .limit(1)
        )
        db.execute(
            update(ProductName)
            .where(ProductName.id == listing.name_id)
            .values(
                uses=ProductName.uses - 1,
                givers=ProductName.givers - (0 if others else 1),
            )
            .execution_options(synchronize_session=False)
        )
    listing.name_id, listing.title_counted = None, False
    if not listing.product_chosen:
        listing.product_id = None


# --- For administrators -------------------------------------------------------
def search(
    db: Session,
    active: bool | None,
    category: str | None,
    q: str | None,
    limit: int,
    cursor: str | None,
) -> dict[str, Any]:
    """The whole list, newest first, with the entries nobody can choose any more."""
    query = select(Product)
    if active is not None:
        query = query.where(Product.active == active)
    if category:
        query = query.where(Product.category == category)
    if q:
        names = func.ar_tokens(Product.name_ar + " " + Product.name_en)
        query = query.where(matches(names, q))
    after = decode_cursor(cursor, uuid.UUID)
    if after:
        query = query.where(Product.id < after[0])
    rows = db.scalars(query.order_by(Product.id.desc()).limit(limit + 1))
    result = page(list(rows), limit, lambda row: encode_cursor(row.id))
    result["items"] = [_for_admin(row) for row in result["items"]]
    return result


def _for_admin(row: Product) -> dict[str, Any]:
    return describe(row) | {"active": row.active}


def names(
    db: Session,
    state: str,
    category: str | None,
    q: str | None,
    limit: int,
    cursor: str | None,
) -> dict[str, Any]:
    query = select(ProductName).where(ProductName.state == state)
    if category:
        query = query.where(ProductName.category == category)
    if q:
        query = query.where(matches(func.ar_tokens(ProductName.typed), q))
    after = decode_cursor(cursor, int, uuid.UUID)
    if after:
        uses, key = after
        query = query.where(
            or_(
                ProductName.uses < uses,
                (ProductName.uses == uses) & (ProductName.id < key),
            )
        )
    query = query.order_by(ProductName.uses.desc(), ProductName.id.desc()).limit(limit + 1)
    result = page(list(db.scalars(query)), limit, lambda row: encode_cursor(row.uses, row.id))
    result["items"] = _describe_names(db, result["items"])
    return result


def _describe_names(db: Session, rows: list[ProductName]) -> list[dict[str, Any]]:
    linked = {row.product_id for row in rows if row.product_id}
    products = {
        product.id: describe(product)
        for product in db.scalars(select(Product).where(Product.id.in_(linked)))
    }
    alike: dict[uuid.UUID, list[dict[str, Any]]] = defaultdict(list)
    score = func.greatest(
        func.similarity(Product.key_ar, ProductName.key),
        func.similarity(Product.key_en, ProductName.key),
    )
    place = func.row_number().over(
        partition_by=ProductName.id,
        order_by=(score.desc(), (Product.category == ProductName.category).desc(), Product.id),
    )
    best = (
        select(ProductName.id.label("name_id"), Product.id.label("product_id"), place.label("n"))
        .join(Product, Product.active & (score >= _ALIKE))
        .where(ProductName.id.in_([row.id for row in rows]))
        .subquery()
    )
    for name_id, product in db.execute(
        select(best.c.name_id, Product)
        .join(Product, Product.id == best.c.product_id)
        .where(best.c.n <= MAX_SIMILAR)
        .order_by(best.c.name_id, best.c.n)
    ):
        alike[name_id].append(describe(product))
    return [
        {
            "id": row.id,
            "text": row.typed,
            "category": row.category,
            "uses": row.uses,
            "givers": row.givers,
            "first_seen": row.first_seen,
            "last_seen": row.last_seen,
            "state": row.state,
            "product": products.get(row.product_id) if row.product_id else None,
            "similar": alike[row.id],
        }
        for row in rows
    ]


def add(db: Session, admin: User, data: ProductIn) -> dict[str, Any]:
    """A new entry. The name it came from, and names that are spelled like it, follow."""
    product = Product(
        id=uuid7(),
        name_ar=data.name_ar,
        name_en=data.name_en,
        key_ar=_key(data.name_ar),
        key_en=_key(data.name_en),
        category=data.category,
        unit_label=data.unit_label or None,
        active=True,
    )
    source = _name(db, data.from_name_id) if data.from_name_id else None
    db.add(product)
    _flush_unique(db)
    same = db.scalars(
        select(ProductName).where(
            ProductName.category == product.category,
            ProductName.key.in_((product.key_ar, product.key_en)),
            ProductName.state == "new",
        )
    ).all()
    for name in {row.id: row for row in (*same, *([source] if source else []))}.values():
        _link(name, product.id)
    audit(db, admin, "product_add", "product", product.id, product.name_ar)
    db.commit()
    return _for_admin(product)


def _flush_unique(db: Session) -> None:
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise invalid("name_ar", "already on the list in this category") from None


def change(db: Session, admin: User, product_id: uuid.UUID, patch: ProductPatch) -> dict[str, Any]:
    product = _product(db, product_id)
    for field in patch.model_fields_set:
        value = getattr(patch, field)
        if value is None and field != "unit_label":
            raise invalid(field, "cannot be empty")
        setattr(product, field, value or None if field == "unit_label" else value)
    product.key_ar, product.key_en = _key(product.name_ar), _key(product.name_en)
    _flush_unique(db)
    audit(db, admin, "product_change", "product", product.id, product.name_ar)
    db.commit()
    return _for_admin(product)


def _product(db: Session, product_id: uuid.UUID) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise AppError("NOT_FOUND")
    return product


def _name(db: Session, name_id: uuid.UUID) -> ProductName:
    name = db.get(ProductName, name_id, with_for_update=True)
    if name is None:
        raise AppError("NOT_FOUND")
    return name


def _link(name: ProductName, product_id: uuid.UUID | None) -> None:
    name.relink = name.relink or name.product_id != product_id
    name.product_id = product_id
    name.state = "linked" if product_id else "ignored"


def link(db: Session, admin: User, name_id: uuid.UUID, product_id: uuid.UUID) -> dict[str, Any]:
    check_choice(db, product_id)
    name = _name(db, name_id)
    _link(name, product_id)
    audit(db, admin, "product_name_link", "product_name", name.id, name.typed)
    db.commit()
    return _describe_names(db, [name])[0]


def ignore(db: Session, admin: User, name_id: uuid.UUID) -> dict[str, Any]:
    name = _name(db, name_id)
    _link(name, None)
    audit(db, admin, "product_name_ignore", "product_name", name.id, name.typed)
    db.commit()
    return _describe_names(db, [name])[0]


# --- For app.worker -----------------------------------------------------------
def count_titles(db: Session, limit: int = BATCH) -> int:
    """Give every new title its ``ProductName``, and the product that name stands for."""
    if not db.scalar(_ONE_WORKER):
        return 0
    rows = db.execute(
        select(
            Listing.id,
            Listing.title,
            Listing.category,
            Listing.provider_id,
            Listing.created_at,
        )
        .where(~Listing.title_counted)
        .order_by(Listing.id)
        .limit(limit)
        .with_for_update(skip_locked=True, key_share=True)
    ).all()
    found: dict[tuple[str, str], list[Any]] = defaultdict(list)
    typed: dict[tuple[str, str], str] = {}
    nameless = []
    for row in rows:
        title = without_long_numbers(row.title)
        key = (row.category, _key(title))
        if key[1]:
            typed.setdefault(key, title)
            found[key].append(row)
        else:
            nameless.append(row.id)
    known = _known_names(db, found, typed)
    for key, offers in sorted(found.items(), key=lambda item: known[item[0]].id):
        _count_name(db, known[key], offers)
    if nameless:
        _mark_counted(db, nameless)
    db.commit()
    return len(rows)


def _known_names(
    db: Session, found: dict[tuple[str, str], list[Any]], typed: dict[tuple[str, str], str]
) -> dict[tuple[str, str], ProductName]:
    if not found:
        return {}
    keys = {key for _, key in found}
    products = {
        (product.category, key): product.id
        for product in db.scalars(
            select(Product).where(
                Product.active, or_(Product.key_ar.in_(keys), Product.key_en.in_(keys))
            )
        )
        for key in (product.key_en, product.key_ar)
    }
    db.execute(
        insert(ProductName)
        .values(
            [
                {
                    "id": uuid7(),
                    "category": key[0],
                    "key": key[1],
                    "typed": typed[key],
                    "uses": 0,
                    "givers": 0,
                    "first_seen": min(offer.created_at for offer in offers),
                    "last_seen": max(offer.created_at for offer in offers),
                    # Somebody typed exactly what a product is called: nothing to decide.
                    "state": "linked" if key in products else "new",
                    "product_id": products.get(key),
                    "relink": False,
                }
                for key, offers in found.items()
            ]
        )
        .on_conflict_do_nothing()
    )
    rows = db.scalars(
        select(ProductName)
        .where(ProductName.key.in_(keys))
        .execution_options(populate_existing=True)
    )
    return {(row.category, row.key): row for row in rows}


def _count_name(db: Session, name: ProductName, offers: list[Any]) -> None:
    givers = {offer.provider_id for offer in offers}
    before = set(
        db.scalars(
            select(Listing.provider_id)
            .where(Listing.name_id == name.id, Listing.provider_id.in_(givers))
            .distinct()
        )
    )
    _mark_counted(db, [offer.id for offer in offers], name)
    db.execute(
        update(ProductName)
        .where(ProductName.id == name.id)
        .values(
            uses=ProductName.uses + len(offers),
            givers=ProductName.givers + len(givers - before),
            last_seen=func.greatest(
                ProductName.last_seen, max(offer.created_at for offer in offers)
            ),
        )
        .execution_options(synchronize_session=False)
    )


def _mark_counted(db: Session, ids: list[uuid.UUID], name: ProductName | None = None) -> None:
    values: dict[str, Any] = {"title_counted": True}
    if name:
        values["name_id"] = name.id
        values["product_id"] = func.coalesce(Listing.product_id, name.product_id)
    db.execute(
        update(Listing)
        .where(Listing.id.in_(ids))
        .values(**values)
        .execution_options(synchronize_session=False)
    )


def carry_over(db: Session, limit: int = BATCH) -> int:
    """After an administrator linked a name: write its product on the offers that have it,
    a batch at a time. A product that a giver chose stays."""
    if not db.scalar(_ONE_WORKER):
        return 0
    name = db.execute(
        select(ProductName.id, ProductName.product_id)
        .where(ProductName.relink)
        .order_by(ProductName.id)
        .limit(1)
    ).first()
    if name is None:
        db.commit()
        return 0
    # Offers before the name, in the order an edit locks them.
    ids = db.scalars(
        select(Listing.id)
        .where(
            Listing.name_id == name.id,
            ~Listing.product_chosen,
            Listing.product_id.is_distinct_from(name.product_id),
        )
        .order_by(Listing.id)
        .limit(limit)
        .with_for_update(key_share=True)
    ).all()
    if ids:
        db.execute(
            update(Listing)
            .where(Listing.id.in_(ids))
            .values(product_id=name.product_id)
            .execution_options(synchronize_session=False)
        )
    if len(ids) < limit:
        db.execute(
            update(ProductName)
            .where(
                ProductName.id == name.id,
                ProductName.product_id.is_not_distinct_from(name.product_id),
            )
            .values(relink=False)
            .execution_options(synchronize_session=False)
        )
    db.commit()
    return limit  # go on at once: there may be another batch or another name
