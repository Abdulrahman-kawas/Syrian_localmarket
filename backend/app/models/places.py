"""The streets of the country, for finding the one under a pin (contract 19.3)."""

from __future__ import annotations

import uuid

from geoalchemy2 import Geometry, WKBElement
from sqlalchemy import CheckConstraint, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class GeoStreet(Base):
    """One street, all its pieces together. ``source`` shops: learned from a verified shop."""

    __tablename__ = "geo_streets"
    __table_args__ = (
        Index("ix_geo_streets_geom", "geom", postgresql_using="gist"),
        Index("ix_geo_streets_name_key", "name_key"),
        Index(
            "ix_geo_streets_search",
            "search",
            postgresql_using="gin",
            postgresql_ops={"search": "gin_trgm_ops"},
        ),
        CheckConstraint("source IN ('osm', 'shops')", name="source"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    name_ar: Mapped[str] = mapped_column(String(80))
    name_en: Mapped[str | None] = mapped_column(String(120))
    # ``app.core.address.street_key`` of the Arabic name.
    name_key: Mapped[str] = mapped_column(String(100))
    # Both names, folded, for a search that forgives spelling.
    search: Mapped[str] = mapped_column(String(240))
    governorate: Mapped[str] = mapped_column(String(5))
    area_ar: Mapped[str] = mapped_column(String(80))
    area_en: Mapped[str] = mapped_column(String(80))
    geom: Mapped[WKBElement] = mapped_column(
        Geometry("MULTILINESTRING", srid=4326, spatial_index=False)
    )
    source: Mapped[str] = mapped_column(String(10))
    # How many verified shops stand there.
    uses: Mapped[int] = mapped_column(default=0)
