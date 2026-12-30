"""Section 14.4: the fixed list of products and the names people type."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Query, Response, status

from app.api.deps import Admin, Db
from app.core.pages import Cursor, Limit, Page
from app.reference import CategorySlug, NameState
from app.schemas.common import NO_NUL
from app.schemas.products import (
    AdminProductOut,
    LinkIn,
    ProductIn,
    ProductNameOut,
    ProductOut,
    ProductPatch,
)
from app.services import products

router = APIRouter(tags=["products"])

Words = Annotated[str | None, Query(min_length=1, max_length=80, pattern=NO_NUL)]


@router.get("/products", response_model=list[ProductOut])
def get_products(
    db: Db,
    response: Response,
    q: Words = None,
    category: CategorySlug | None = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 12,
) -> Any:
    response.headers["Cache-Control"] = "max-age=300"
    return products.suggest(db, q, category, limit)


@router.get("/admin/product-names", response_model=Page[ProductNameOut])
def get_product_names(
    _: Admin,
    db: Db,
    state: NameState = "new",
    category: CategorySlug | None = None,
    q: Words = None,
    limit: Limit = 20,
    cursor: Cursor = None,
) -> Any:
    return products.names(db, state, category, q, limit, cursor)


@router.get("/admin/products", response_model=Page[AdminProductOut])
def get_all_products(
    _: Admin,
    db: Db,
    active: bool | None = None,
    category: CategorySlug | None = None,
    q: Words = None,
    limit: Limit = 20,
    cursor: Cursor = None,
) -> Any:
    return products.search(db, active, category, q, limit, cursor)


@router.post("/admin/products", status_code=status.HTTP_201_CREATED, response_model=AdminProductOut)
def post_product(data: ProductIn, who: Admin, db: Db) -> Any:
    return products.add(db, who, data)


@router.patch("/admin/products/{product_id}", response_model=AdminProductOut)
def patch_product(product_id: uuid.UUID, patch: ProductPatch, who: Admin, db: Db) -> Any:
    return products.change(db, who, product_id, patch)


@router.post("/admin/product-names/{name_id}/link", response_model=ProductNameOut)
def link_name(name_id: uuid.UUID, data: LinkIn, who: Admin, db: Db) -> Any:
    return products.link(db, who, name_id, data.product_id)


@router.post("/admin/product-names/{name_id}/ignore", response_model=ProductNameOut)
def ignore_name(name_id: uuid.UUID, who: Admin, db: Db) -> Any:
    return products.ignore(db, who, name_id)
