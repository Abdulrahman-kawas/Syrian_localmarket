"""Section 14.4: the fixed list of products and the names people type."""

from __future__ import annotations

import uuid
from typing import Annotated

from pydantic import BaseModel

from app.core.types import Ts
from app.reference import CategorySlug, NameState
from app.schemas.common import Out, text

ProductText = Annotated[str, text(2, 80)]


class ProductOut(Out):
    id: uuid.UUID
    name_ar: str
    name_en: str
    category: CategorySlug
    unit_label: str | None


class AdminProductOut(ProductOut):
    active: bool


class ProductNameOut(Out):
    id: uuid.UUID
    text: str
    category: CategorySlug
    uses: int
    givers: int
    first_seen: Ts
    last_seen: Ts
    state: NameState
    product: ProductOut | None
    similar: list[ProductOut]


class ProductIn(BaseModel):
    name_ar: ProductText
    name_en: ProductText
    category: CategorySlug
    unit_label: Annotated[str, text(0, 30)] | None = None
    from_name_id: uuid.UUID | None = None


class ProductPatch(BaseModel):
    name_ar: ProductText | None = None
    name_en: ProductText | None = None
    category: CategorySlug | None = None
    unit_label: Annotated[str, text(0, 30)] | None = None
    active: bool | None = None


class LinkIn(BaseModel):
    product_id: uuid.UUID
