"""Fill the table of streets from open data (contract 19.3): ``python -m app.geo.streets SOURCE``.

SOURCE is one of

* an OpenStreetMap extract, ``.osm.xml`` (also ``.gz`` or ``.bz2``), or ``.osm.pbf``, which
  needs ``pip install osmium``. Geofabrik offers one of Syria.
* the folder ``website/streets``: the packs of the fourteen cities that the website brings
  along. Enough for a trial, and nothing has to be downloaded.

Run it again whenever there is newer data: the streets from OpenStreetMap are replaced,
those learned from verified shops stay. © OpenStreetMap contributors, ODbL.
"""

from __future__ import annotations

import base64
import bz2
import gzip
import json
import re
import sys
import uuid
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Any
from xml.etree import ElementTree

from sqlalchemy import delete, insert, text
from sqlalchemy.orm import Session

from app.core.address import street_key
from app.geo import area_name, governorate_at, tile_corner
from app.models import GeoStreet

_NAMESPACE = uuid.UUID("0c0f7f3e-6a47-4b0e-9a53-6f0f5b0a2d19")
_ARABIC = re.compile("[\u0621-\u064a]")
_LONG = 80
# Ways that carry a name but are no address.
_NOT_A_STREET = {"proposed", "construction", "abandoned", "platform", "raceway", "bus_stop"}
# Two pieces of the same name belong together when they are closer than this, in degrees
# (about 300 m): the other side of an avenue, or the part behind a roundabout.
_GAP = 0.003
_BATCH = 2_000

Line = list[tuple[float, float]]  # longitude, latitude


@dataclass(frozen=True)
class Piece:
    name_ar: str
    name_en: str | None
    line: Line


def _piece(tags: dict[str, str], line: Line) -> Piece | None:
    name = tags.get("name", "")
    arabic = tags.get("name:ar") or name
    english = tags.get("name:en") or (name if name and not _ARABIC.search(name) else None)
    if not arabic.strip() or len(line) < 2:
        return None
    return Piece(" ".join(arabic.split())[:_LONG], english[:120] if english else None, line)


# --- An extract of OpenStreetMap ----------------------------------------------
def read_xml(path: Path) -> Iterator[Piece]:
    """Ways come after the nodes they need, so the file is read twice and never kept whole."""
    ways: list[tuple[dict[str, str], list[str]]] = []
    for way in _elements(path, "way"):
        tags = {tag.get("k", ""): tag.get("v", "") for tag in way.iter("tag")}
        if "highway" in tags and tags["highway"] not in _NOT_A_STREET and "name" in tags:
            ways.append((tags, [nd.get("ref", "") for nd in way.iter("nd")]))
    needed = {ref for _, refs in ways for ref in refs}
    spots = {
        node.get("id", ""): (float(node.get("lon", "")), float(node.get("lat", "")))
        for node in _elements(path, "node")
        if node.get("id") in needed
    }
    for tags, refs in ways:
        piece = _piece(tags, [spots[ref] for ref in refs if ref in spots])
        if piece:
            yield piece


def _elements(path: Path, kind: str) -> Iterator[ElementTree.Element]:
    with _opened(path) as handle:
        # The file is chosen by whoever runs the server, not by its visitors.
        steps = ElementTree.iterparse(handle, events=("start", "end"))  # noqa: S314
        _, root = next(steps)
        for event, element in steps:
            if event == "end" and element.tag in ("node", "way", "relation"):
                if element.tag == kind:
                    yield element
                root.clear()


def _opened(path: Path) -> IO[bytes]:
    if path.suffix == ".gz":
        return gzip.open(path)  # type: ignore[return-value]
    return bz2.open(path) if path.suffix == ".bz2" else path.open("rb")


def read_pbf(path: Path) -> Iterator[Piece]:
    try:
        import osmium
    except ImportError:
        sys.exit("Reading .osm.pbf needs one more package: pip install osmium")
    ways = osmium.FileProcessor(str(path)).with_locations()
    for way in ways.with_filter(osmium.filter.KeyFilter("highway")):
        if not isinstance(way, osmium.osm.Way) or "name" not in way.tags:
            continue
        if way.tags["highway"] in _NOT_A_STREET:
            continue
        line = [(node.lon, node.lat) for node in way.nodes if node.location.valid()]
        piece = _piece({tag.k: tag.v for tag in way.tags}, line)
        if piece:
            yield piece


# --- The packs of the website -------------------------------------------------
def read_packs(folder: Path) -> Iterator[Piece]:
    """Vector tiles, of which only the layer with the names of the streets is read."""
    for pack in sorted(folder.glob("*.json")):
        tiles = json.loads(pack.read_text(encoding="utf-8"))
        for name, body in sorted(tiles.items()) if isinstance(tiles, dict) else ():
            z, x, y = (int(part) for part in name.split("/"))
            if z == 14:
                yield from _tile(gzip.decompress(base64.b64decode(body)), x, y)


def _tile(raw: bytes, x: int, y: int) -> Iterator[Piece]:
    for number, layer in _fields(raw):
        if number != 3:
            continue
        parts = list(_fields(layer))
        if next(v for n, v in parts if n == 1) != b"transportation_name":
            continue
        keys = [v.decode() for n, v in parts if n == 3]
        values = [next((v for n, v in _fields(v) if n == 1), b"") for n, v in parts if n == 4]
        extent = next((v for n, v in parts if n == 5), 4096)
        for feature in (dict(_fields(v)) for n, v in parts if n == 2):
            if feature.get(3) != 2:  # lines only
                continue
            numbers = _packed(feature.get(2, b""))
            pairs = zip(numbers[::2], numbers[1::2], strict=True)
            tags = {keys[k]: values[v].decode() for k, v in pairs if values[v]}
            for line in _lines(_packed(feature[4])):
                corners = [tile_corner(x + a / extent, y + b / extent, 14) for a, b in line]
                piece = _piece(tags, [(round(lng, 6), round(lat, 6)) for lat, lng in corners])
                if piece:
                    yield piece


def _varint(raw: bytes, at: int) -> tuple[int, int]:
    value = shift = 0
    while True:
        byte = raw[at]
        at += 1
        value |= (byte & 127) << shift
        shift += 7
        if byte < 128:
            return value, at


def _fields(raw: bytes) -> Iterator[tuple[int, Any]]:
    """The fields of a protocol buffer: numbers as numbers, everything else as bytes."""
    at = 0
    while at < len(raw):
        key, at = _varint(raw, at)
        kind = key & 7
        if kind == 0:
            value, at = _varint(raw, at)
            yield key >> 3, value
            continue
        if kind == 2:
            size, at = _varint(raw, at)
        else:
            size = 4 if kind == 5 else 8
        yield key >> 3, raw[at : at + size]
        at += size


def _packed(raw: bytes) -> list[int]:
    at, numbers = 0, []
    while at < len(raw):
        number, at = _varint(raw, at)
        numbers.append(number)
    return numbers


def _lines(commands: list[int]) -> Iterator[list[tuple[int, int]]]:
    at = x = y = 0
    line: list[tuple[int, int]] = []
    while at < len(commands):
        command, count = commands[at] & 7, commands[at] >> 3
        at += 1
        if command == 1 and line:
            yield line
            line = []
        for _ in range(count if command in (1, 2) else 0):
            x += (commands[at] >> 1) ^ -(commands[at] & 1)
            y += (commands[at + 1] >> 1) ^ -(commands[at + 1] & 1)
            at += 2
            line.append((x, y))
    if line:
        yield line


# --- Into the table -----------------------------------------------------------
_JOIN = text("""
    SELECT key, name_ar, name_en, ST_AsEWKT(geom, 6) AS geom, ST_X(middle) AS lng, ST_Y(middle) AS lat
    FROM (
        SELECT key,
               mode() WITHIN GROUP (ORDER BY name_ar) AS name_ar,
               mode() WITHIN GROUP (ORDER BY name_en) AS name_en,
               ST_Multi(ST_LineMerge(ST_UnaryUnion(ST_Collect(geom ORDER BY id)))) AS geom,
               ST_Centroid(ST_Collect(geom ORDER BY id)) AS middle
        FROM (
            SELECT *, ST_ClusterDBSCAN(geom, :gap, 1) OVER (PARTITION BY key ORDER BY id) AS part
            FROM street_pieces
        ) AS pieces
        GROUP BY key, part
    ) AS streets
    WHERE GeometryType(geom) = 'MULTILINESTRING'
    ORDER BY key, lng, lat
""")


def store(db: Session, pieces: Iterable[Piece]) -> int:
    """Replace the streets that came from OpenStreetMap. The same data gives the same table."""
    from app.services.streets import search_text

    db.execute(
        text(
            "CREATE TEMP TABLE street_pieces (id serial, key text, name_ar text, name_en text,"
            " geom geometry(LINESTRING, 4326)) ON COMMIT DROP"
        )
    )
    add = text(
        "INSERT INTO street_pieces (key, name_ar, name_en, geom)"
        " VALUES (:key, :name_ar, :name_en, ST_GeomFromText(:line, 4326))"
    )
    batch: list[dict[str, Any]] = []
    for piece in pieces:
        points = ", ".join(f"{lng:.6f} {lat:.6f}" for lng, lat in piece.line)
        batch.append(
            {
                "key": street_key(piece.name_ar) or piece.name_ar,
                "name_ar": piece.name_ar,
                "name_en": piece.name_en,
                "line": f"LINESTRING({points})",
            }
        )
        if len(batch) >= _BATCH:
            db.execute(add, batch)
            batch.clear()
    if batch:
        db.execute(add, batch)
    db.execute(delete(GeoStreet).where(GeoStreet.source == "osm"))
    rows = []
    for street in db.execute(_JOIN, {"gap": _GAP}):
        governorate = governorate_at(street.lat, street.lng)
        if governorate is None:
            continue  # an extract reaches a little beyond the border
        area = area_name(street.lat, street.lng, governorate)
        rows.append(
            {
                "id": uuid.uuid5(_NAMESPACE, f"{street.key}|{street.lng:.4f}|{street.lat:.4f}"),
                "name_ar": street.name_ar,
                "name_en": street.name_en,
                "name_key": street.key,
                "search": search_text(street.name_ar, street.name_en),
                "governorate": governorate,
                "area_ar": area.name_ar,
                "area_en": area.name_en,
                "geom": street.geom,
                "source": "osm",
                "uses": 0,
            }
        )
    for start in range(0, len(rows), _BATCH):
        db.execute(insert(GeoStreet), rows[start : start + _BATCH])
    db.commit()
    db.execute(text("ANALYZE geo_streets"))
    db.commit()
    return len(rows)


def read(source: Path) -> Iterator[Piece]:
    if source.is_dir():
        return read_packs(source)
    return read_pbf(source) if source.suffix == ".pbf" else read_xml(source)


def main() -> None:
    from app.db.session import SessionLocal

    if len(sys.argv) != 2 or not Path(sys.argv[1]).exists():
        sys.exit(__doc__)
    with SessionLocal() as db:
        print(f"{store(db, read(Path(sys.argv[1])))} streets. © OpenStreetMap contributors, ODbL")


if __name__ == "__main__":
    main()
