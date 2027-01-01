"""The map, street by street (contract 19, items 71 to 76)."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import select, text

from app.core.address import line, street_key
from app.core.config import settings
from app.db.session import SessionLocal
from app.geo.streets import Piece, read_packs, read_xml, store
from app.models import GeoStreet, Provider
from app.services.texts import push
from tests.conftest import requires_db
from tests.databases import BACKEND
from tests.world import ALEPPO, Person, World, ok, refused

LAT, LNG = 33.5138, 36.2765
# One metre, in degrees, near Damascus.
NORTH, EAST = 1 / 111_195, 1 / 92_700
BAGHDAD = {"street": "شارع بغداد", "building": "12", "floor": "3", "landmark": "جنب جامع النور"}
VIEW = {"bbox": "36.23,33.47,36.32,33.56"}


def _anybody(world: World, path: str, **params: Any) -> Any:
    """Asked without an account."""
    return world.client.get(f"/api/v1{path}", params=params)


def _patch(person: Person, shop: dict[str, Any], **fields: Any) -> Any:
    return person.request("PATCH", f"/providers/{shop['id']}", json=fields)


def _streets(*pieces: Piece) -> int:
    with SessionLocal() as db:
        return store(db, pieces)


def _east_west(name: str, metres_north: float, english: str | None = None) -> Piece:
    lat = LAT + metres_north * NORTH
    return Piece(name, english, [(LNG - 0.002, lat), (LNG + 0.002, lat)])


# --- The parts of an address --------------------------------------------------
def test_the_line_keeps_the_order_of_the_contract() -> None:
    parts = {**BAGHDAD, "quarter": "المزرعة"}
    assert line(parts) == "شارع بغداد، بناء 12، طابق 3، جنب جامع النور، المزرعة"
    assert line({"building": "البناية الزرقا", "floor": "أرضي"}) == "البناية الزرقا، أرضي"
    assert line({"building": "٧"}) == "بناء ٧"
    assert line({}) is None
    longest = {"quarter": 60, "street": 80, "building": 40, "floor": 20, "landmark": 120}
    assert len(line({part: "ا" * size for part, size in longest.items()}) or "") <= 300


@pytest.mark.parametrize(
    ("one", "other", "same"),
    [
        ("شارع بغداد", "بغداد", True),
        ("شارع الحمرا", "شارع  الحمراء", True),
        ("شارع 29 أيار", "شارع ٢٩ ايار", True),
        ("Baghdad Street", "baghdad st", True),
        ("شارع بغداد", "شارع حلب", False),
        ("طريق حمص", "شارع حمص", False),
        ("شارع", "شارع", True),
    ],
)
def test_spellings_of_one_street(one: str, other: str, same: bool) -> None:
    assert (street_key(one) == street_key(other)) is same


@requires_db
def test_a_shop_gives_its_address_in_parts(world: World) -> None:
    owner = world.person()
    shop = owner.open_shop(address=BAGHDAD)
    assert shop["address"] == {**BAGHDAD, "quarter": None}
    assert shop["address_note"] == "شارع بغداد، بناء 12، طابق 3، جنب جامع النور"
    bread = owner.sell(shop["id"])
    seen = world.person().get(f"/listings/{bread['id']}")
    assert (seen["address"], seen["address_note"]) == (shop["address"], shop["address_note"])
    assert world.person().claim(bread)["pickup"]["address"] == shop["address"]

    moved = ok(_patch(owner, shop, address={"landmark": "مقابل الفرن"}))
    assert (moved["address"]["street"], moved["address_note"]) == (None, "مقابل الفرن")
    assert owner.get(f"/listings/{bread['id']}")["address_note"] == "مقابل الفرن"
    # An older client knows only the line. Then the parts would say something else.
    typed = ok(_patch(owner, shop, address_note="خلف السوق"))
    assert (typed["address"], typed["address_note"]) == (None, "خلف السوق")


@requires_db
def test_what_is_not_an_address(world: World) -> None:
    body = {"name": "فرن", "kind": "bakery", "lat": LAT, "lng": LNG}
    owner = world.person()
    for address in (
        {"building": "12", "quarter": "المزة"},
        {"street": "شارع بغداد 0944 555 666"},
        {"landmark": "دقوا ٠٩٤٤٥٥٥٦٦٦"},
        {"street": "ا" * 81},
    ):
        refused(owner.post("/providers", {**body, "address": address}), "VALIDATION_ERROR")


@requires_db
def test_a_home_says_where_it_is_only_after_agreeing(world: World) -> None:
    giver, taker = world.person("ليلى"), world.person("سامية")
    meal = giver.share(address=BAGHDAD, address_note=None)
    claim = taker.claim(meal)
    for answer in (
        world.look(f"/listings/{meal['id']}"),
        world.look("/listings", params={"lat": LAT, "lng": LNG}),
        world.look("/map", params={**VIEW, "zoom": 15}),
        _anybody(world, "/shops", **VIEW),
        world.look("/shops", params=VIEW),
        _anybody(world, "/shops/on-street", street="شارع بغداد", lat=LAT, lng=LNG),
        _anybody(world, "/geo/address", lat=LAT, lng=LNG),
        _anybody(world, "/geo/search", q="بغداد"),
        taker.request("GET", f"/claims/{claim['id']}"),
    ):
        ok(answer)
        assert "بغداد" not in answer.text and "النور" not in answer.text
    ok(giver.act(claim, "accept"))
    pickup = taker.see(claim)["pickup"]
    assert pickup["address"] == {**BAGHDAD, "quarter": None}
    assert pickup["address_note"].startswith("شارع بغداد")


@requires_db
def test_a_home_may_change_its_address(world: World) -> None:
    giver = world.person("ليلى")
    meal = giver.share(address=BAGHDAD, address_note=None)
    path = f"/listings/{meal['id']}"

    def kept() -> tuple[Any, Any]:
        with SessionLocal() as db:
            query = text("SELECT address ->> 'street', address_note FROM listings")
            row = db.execute(query).one()
            return row[0], row[1]

    ok(giver.request("PATCH", path, json={"title": "مجدرة برز"}))
    assert kept() == ("شارع بغداد", "شارع بغداد، بناء 12، طابق 3، جنب جامع النور")
    ok(giver.request("PATCH", path, json={"address": {"street": "شارع حلب"}}))
    assert kept() == ("شارع حلب", "شارع حلب")
    ok(giver.request("PATCH", path, json={"address_note": "عند الساحة"}))
    assert kept() == (None, "عند الساحة")


# --- Shops on the map ---------------------------------------------------------
@requires_db
def test_a_shop_is_on_the_map_from_the_start(world: World) -> None:
    owner = world.person()
    shop = owner.open_shop(address=BAGHDAD, phone="0944555666")
    [pin] = ok(_anybody(world, "/shops", **VIEW))["items"]
    assert pin == {
        "id": shop["id"],
        "name": "فرن الحي",
        "kind": "bakery",
        "lat": LAT,
        "lng": LNG,
        "verified": False,
        "address": {**BAGHDAD, "quarter": None},
        "live_offers": None,
    }
    assert ok(world.look("/shops", params=VIEW))["items"][0]["live_offers"] == 0
    owner.sell(shop["id"])
    assert ok(world.look("/shops", params=VIEW))["items"][0]["live_offers"] == 1
    assert ok(_anybody(world, "/shops", **VIEW))["items"][0]["live_offers"] is None
    world.approve(owner, shop["id"])
    assert ok(_anybody(world, "/shops", **VIEW))["items"][0]["verified"] is True


@requires_db
def test_the_view_of_shops(world: World, monkeypatch) -> None:
    owner = world.person()
    for name, kind, north in (("فرن أ", "bakery", 0), ("بقالة ب", "grocery", 900)):
        owner.open_shop(name=name, kind=kind, lat=LAT + north * NORTH)
    owner.open_shop(name="فرن حلب", lat=ALEPPO[0], lng=ALEPPO[1])

    def names(**params: Any) -> list[str]:
        return [s["name"] for s in ok(_anybody(world, "/shops", **{**VIEW, **params}))["items"]]

    assert sorted(names()) == ["بقالة ب", "فرن أ"]
    assert names(kind="grocery") == ["بقالة ب"]
    assert names(q="فرن") == ["فرن أ"]
    assert names(bbox=f"36.27,{LAT + 500 * NORTH},36.28,33.53") == ["بقالة ب"]
    for bbox in ("36,33,36.2,33.05", "36,33,36.05,33.2", "1,2,3", "a,b,c,d"):
        refused(_anybody(world, "/shops", bbox=bbox), "VALIDATION_ERROR")
    monkeypatch.setattr("app.services.shops.MAX_SHOPS", 1)
    # The one in the middle of the view stays when there are too many.
    around = f"36.27,{LAT - 0.02},36.28,{LAT + 0.02}"
    first = ok(_anybody(world, "/shops", bbox=around))
    assert ([s["name"] for s in first["items"]], first["capped"]) == (["فرن أ"], True)


@requires_db
def test_shops_at_one_and_the_same_door_keep_their_order(world: World) -> None:
    owners = [world.person() for _ in range(4)]
    shops = [o.open_shop(name=f"دكان {n}") for n, o in enumerate(owners, 1)]
    names = [shop["name"] for shop in shops]
    for owner, shop in zip(reversed(owners), reversed(shops), strict=True):
        ok(owner.request("PATCH", f"/providers/{shop['id']}", json={"phone": "0944555666"}))
        assert [s["name"] for s in ok(_anybody(world, "/shops", **VIEW))["items"]] == names
        near = ok(world.look("/geo/address", params={"lat": LAT, "lng": LNG}))["near"]
        assert [s["name"] for s in near] == names


@requires_db
def test_a_suspended_or_blocked_shop_is_not_shown(world: World) -> None:
    owner, viewer = world.person(), world.person()
    shop = owner.open_shop(address=BAGHDAD)
    here = {"lat": LAT, "lng": LNG}
    claim = viewer.claim(owner.sell(shop["id"]))
    ok(viewer.act(claim, "cancel"))
    ok(viewer.post("/blocks", {"claim_id": claim["id"]}), 201)
    assert viewer.get("/shops", **VIEW)["items"] == []
    assert viewer.get("/shops/on-street", street="بغداد", **here)["items"] == []
    path = f"/admin/providers/{shop['id']}/suspend"
    ok(world.admin().post(path, {"on": True, "reason": "بلا سبب"}))
    assert ok(_anybody(world, "/shops", **VIEW))["items"] == []
    assert ok(_anybody(world, "/geo/address", **here))["near"] == []
    assert ok(_anybody(world, "/geo/search", q="فرن الحي")) == []


@requires_db
def test_the_list_of_shops_cannot_simply_be_copied(world: World, monkeypatch) -> None:
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr("app.core.rate_limit._SHOPS_PER_MINUTE", 3)
    here = {"street": "بغداد", "lat": LAT, "lng": LNG}
    codes = [_anybody(world, "/shops", **VIEW).status_code for _ in range(2)]
    codes += [_anybody(world, "/shops/on-street", **here).status_code for _ in range(2)]
    assert codes == [200, 200, 200, 429]
    assert world.person().request("GET", "/shops", params=VIEW).status_code == 200
    assert _anybody(world, "/geo/address", lat=LAT, lng=LNG).status_code == 200


@requires_db
def test_a_bad_token_is_not_a_visitor(world: World) -> None:
    headers = {"Authorization": "Bearer nonsense"}
    answer = world.client.get("/api/v1/shops", params=VIEW, headers=headers)
    refused(answer, "UNAUTHORIZED")


# --- One street ---------------------------------------------------------------
@requires_db
def test_the_shops_of_a_street_in_the_order_one_walks(world: World) -> None:
    _streets(_east_west("شارع بغداد", 0, "Baghdad Street"))
    owner = world.person()
    for name, east, street in (
        ("ثالث", 500, "بغداد"),
        ("أول", -300, "شارع بغداد"),
        ("ثاني", 100, "شارع بغداد"),
        ("غير شارع", 50, "شارع حلب"),
        ("بعيد", 2000, "شارع بغداد"),
    ):
        owner.open_shop(name=name, lng=LNG + east * EAST, address={"street": street})
    for asked in ("شارع بغداد", "بغداد", "Baghdad Street"):
        found = ok(_anybody(world, "/shops/on-street", street=asked, lat=LAT, lng=LNG))
        names = [shop["name"] for shop in found["items"]]
        assert names in (["أول", "ثاني", "ثالث"], ["ثالث", "ثاني", "أول"]), asked


# --- Under the pin ------------------------------------------------------------
@requires_db
def test_the_streets_under_a_pin(world: World) -> None:
    _streets(
        _east_west("شارع بغداد", 0, "Baghdad Street"),
        _east_west("شارع حلب", 40),
        _east_west("شارع العابد", 55),
        _east_west("شارع الباكستان", -50),
        _east_west("شارع بعيد", 90),
    )
    found = ok(_anybody(world, "/geo/address", lat=LAT + 10 * NORTH, lng=LNG))
    assert (found["supported"], found["governorate"]) == (True, "SY-DI")
    assert found["place"]["name_ar"]
    streets = found["streets"]
    assert [s["name_ar"] for s in streets] == ["شارع بغداد", "شارع حلب", "شارع العابد"]
    assert streets[0]["name_en"] == "Baghdad Street" and streets[1]["name_en"] is None
    for street, metres in zip(streets, (10, 30, 45), strict=True):
        assert abs(street["distance_m"] - metres) <= 1
    far = ok(_anybody(world, "/geo/address", lat=LAT + 151 * NORTH, lng=LNG))
    assert far["streets"] == [], "61 metres are too far"


@requires_db
def test_a_pin_abroad(world: World) -> None:
    assert ok(_anybody(world, "/geo/address", lat=33.8938, lng=35.5018)) == {
        "supported": False,
        "governorate": None,
        "place": None,
        "quarter": None,
        "streets": [],
        "near": [],
    }


@requires_db
def test_a_shop_that_already_stands_there(world: World) -> None:
    owner = world.person()
    close = owner.open_shop(name="فرن الحي", lat=LAT + 20 * NORTH)
    owner.open_shop(name="بعيد شوي", lat=LAT + 45 * NORTH)
    near = ok(_anybody(world, "/geo/address", lat=LAT, lng=LNG))["near"]
    assert near == [
        {"id": close["id"], "name": "فرن الحي", "kind": "bakery", "distance_m": 20},
    ]


# --- By name ------------------------------------------------------------------
@requires_db
def test_finding_places_streets_and_shops(world: World) -> None:
    aleppo = [(ALEPPO[1], ALEPPO[0]), (ALEPPO[1] + 0.002, ALEPPO[0])]
    _streets(
        _east_west("شارع الميدان", 0, "Al Midan Street"),
        Piece("شارع الميدان", None, aleppo),
        _east_west("شارع الجلاء", 200),
    )
    world.person().open_shop(name="حلويات الميدان")

    def hits(q: str, **params: Any) -> list[tuple[str, str]]:
        found = ok(_anybody(world, "/geo/search", q=q, **params))
        return [(hit["type"], hit["governorate"]) for hit in found]

    here = {"lat": LAT, "lng": LNG}
    found = hits("الميدان", **here)
    assert found[0] == ("place", "SY-DI"), "the quarter itself"
    assert found.index(("street", "SY-DI")) < found.index(("street", "SY-HL")), "nearer first"
    assert ("shop", "SY-DI") in found
    assert ("street", "SY-DI") not in hits("الميدان", governorate="SY-HL")
    # Written differently, and with a letter missing.
    for typed in ("شارع الجلا", "الجلاء", "ميدان", "midan"):
        assert "street" in {kind for kind, _ in hits(typed, **here)}, typed
    first = ok(_anybody(world, "/geo/search", q="الجلاء", **here))[0]
    assert abs(first["lng"] - LNG) < 0.0021 and first["name_ar"] == "شارع الجلاء"
    assert len(hits("الميدان", limit=1)) == 1
    refused(_anybody(world, "/geo/search", q="الميدان", lat=LAT), "VALIDATION_ERROR")
    refused(_anybody(world, "/geo/search", q="ا"), "VALIDATION_ERROR")


# --- A verified shop that moves -----------------------------------------------
@pytest.fixture
def verified(world: World) -> tuple[Person, dict[str, Any]]:
    owner = world.person("عبد الرحمن")
    shop = owner.open_shop(address=BAGHDAD)
    world.approve(owner, shop["id"])
    return owner, shop


@requires_db
@pytest.mark.parametrize("approve", [True, False])
def test_a_verified_shop_waits_before_it_moves(world: World, verified, approve: bool) -> None:
    owner, shop = verified
    bread = owner.sell(shop["id"])
    to = {"lat": LAT + 150 * NORTH, "lng": LNG}
    asked = ok(_patch(owner, shop, **to, address={"street": "شارع حلب"}))
    assert asked["location"]["lat"] == LAT, "the old point stays public"
    assert asked["address"]["street"] == "شارع بغداد"
    assert (asked["trust"]["verified"], asked["verify_pending"]) == (True, True)

    admin = world.admin()
    [row] = admin.get("/admin/verifications", state="pending")["items"]
    assert row["move"]["from"] == {"lat": LAT, "lng": LNG} and row["move"]["to"] == to
    assert row["move"]["distance_m"] == 150 and row["move"]["address"]["street"] == "شارع حلب"
    body = {"approve": approve, "reason": None if approve else "ما لقيناه هنيك"}
    ok(admin.post(f"/admin/verifications/{row['id']}/decide", body))

    told = owner.get("/users/me/notices")["items"][0]
    assert told["data"]["move"] is True
    title, text = push(told["type"], "ar", told["data"])
    assert "المكان الجديد" in title and (approve or "وموثّق" in text)

    now = owner.get(f"/providers/{shop['id']}")
    assert (now["trust"]["verified"], now["verify_pending"]) == (True, False)
    assert now["location"]["lat"] == (to["lat"] if approve else LAT)
    assert now["address"]["street"] == ("شارع حلب" if approve else "شارع بغداد")
    offer = owner.get(f"/listings/{bread['id']}")
    assert offer["location"]["lat"] == now["location"]["lat"]
    assert offer["address"] == now["address"] and offer["provider"]["verified"] is True


@requires_db
def test_a_request_to_move_can_change_or_be_taken_back(world: World, verified) -> None:
    owner, shop = verified
    admin = world.admin()

    def waiting() -> list[int]:
        rows = admin.get("/admin/verifications", state="pending")["items"]
        return [row["move"]["distance_m"] for row in rows]

    ok(_patch(owner, shop, lat=LAT + 150 * NORTH, lng=LNG))
    ok(_patch(owner, shop, lat=LAT + 400 * NORTH, lng=LNG))
    assert waiting() == [400]
    # A form that sends everything it shows does not take the request back.
    ok(_patch(owner, shop, lat=LAT, lng=LNG, phone="0944555666"))
    assert waiting() == [400]
    stays = ok(_patch(owner, shop, lat=LAT + 5 * NORTH, lng=LNG))
    assert waiting() == [] and stays["verify_pending"] is False
    assert stays["trust"]["verified"] is True


@requires_db
def test_a_new_name_ends_the_waiting(world: World, verified) -> None:
    """Without the mark nothing is left to protect, so the shop stands where it asked to."""
    owner, shop = verified
    to = {"lat": LAT + 150 * NORTH, "lng": LNG}
    ok(_patch(owner, shop, **to, address={"street": "شارع حلب"}, address_note="سطر قديم"))
    assert owner.get(f"/providers/{shop['id']}")["address_note"].startswith("شارع بغداد")
    renamed = ok(_patch(owner, shop, name="فرن تاني"))
    assert (renamed["trust"]["verified"], renamed["verify_pending"]) == (False, False)
    assert renamed["location"]["lat"] == to["lat"] and renamed["address_note"] == "شارع حلب"
    assert world.admin().get("/admin/verifications", state="pending")["items"] == []


@requires_db
def test_an_ordinary_request_is_no_move(world: World) -> None:
    owner = world.person()
    row = world.approve(owner, owner.open_shop()["id"])
    assert row["move"] is None


# --- The map learns -----------------------------------------------------------
@requires_db
def test_a_street_is_learned_from_a_verified_shop_only(world: World) -> None:
    owner = world.person()
    shop = owner.open_shop(address={"street": "شارع الياسمين"})
    here = {"lat": LAT, "lng": LNG}
    assert ok(_anybody(world, "/geo/address", **here))["streets"] == []
    world.approve(owner, shop["id"])
    [street] = ok(_anybody(world, "/geo/address", **here))["streets"]
    assert street == {"name_ar": "شارع الياسمين", "name_en": None, "distance_m": 0}
    neighbour = world.person()
    other = neighbour.open_shop(name="بقالة", address={"street": "الياسمين"}, lng=LNG + 40 * EAST)
    world.approve(neighbour, other["id"])
    with SessionLocal() as db:
        [row] = db.scalars(select(GeoStreet))
        assert (row.source, row.uses) == ("shops", 2)
    # New data from OpenStreetMap does not touch what the shops taught.
    _streets(_east_west("شارع بغداد", 0))
    with SessionLocal() as db:
        assert set(db.scalars(select(GeoStreet.source))) == {"osm", "shops"}


# --- Reading open data --------------------------------------------------------
@requires_db
def test_reading_an_extract_twice_gives_the_same_table() -> None:
    def table() -> list[tuple[Any, ...]]:
        with SessionLocal() as db:
            columns = "id, name_ar, name_en, name_key, governorate, area_ar, ST_AsText(geom)"
            query = text(f"SELECT {columns} FROM geo_streets ORDER BY id")  # noqa: S608
            return [tuple(row) for row in db.execute(query)]

    extract = BACKEND / "tests" / "fixtures" / "streets.osm.xml"
    with SessionLocal() as db:
        assert store(db, read_xml(extract)) == 3
    first = table()
    assert sorted(row[1] for row in first) == ["شارع الثورة", "شارع النصر", "طريق الصالحية"]
    by_name = {row[1]: row for row in first}
    assert by_name["شارع النصر"][2] == "Al Nasr Street"
    assert by_name["شارع الثورة"][6].count("(") == 2, "two pieces that touch became one"
    assert by_name["طريق الصالحية"][4] == "SY-DI"
    with SessionLocal() as db:
        assert store(db, read_xml(extract)) == 3
    assert table() == first


@requires_db
def test_the_packs_of_the_website_name_the_streets_of_the_cities(world: World) -> None:
    packs = BACKEND.parent / "website" / "streets"
    with SessionLocal() as db:
        assert store(db, read_packs(packs)) > 1000
        governorates = set(db.scalars(select(GeoStreet.governorate).distinct()))
    assert len(governorates) >= 12
    found = ok(_anybody(world, "/geo/search", q="شارع بغداد", lat=LAT, lng=LNG))
    street = next(hit for hit in found if hit["type"] == "street")
    assert (street["name_ar"], street["governorate"]) == ("شارع بغداد", "SY-DI")
    under = ok(_anybody(world, "/geo/address", lat=street["lat"], lng=street["lng"]))
    assert "شارع بغداد" in [s["name_ar"] for s in under["streets"]]


@requires_db
def test_every_shop_of_the_table_is_reached_through_the_index() -> None:
    """The query must repeat the index word for word."""
    from app.services import shops

    box = shops.around(LAT, LNG, 1)
    query = select(Provider.id).where(shops._OPEN, shops.in_box(box))
    with SessionLocal() as db:
        db.execute(text("SET LOCAL enable_seqscan = off"))
        compiled = query.compile(
            dialect=db.get_bind().dialect, compile_kwargs={"literal_binds": True}
        )
        plan = "\n".join(db.scalars(text(f"EXPLAIN {compiled}")))
    assert "ix_providers_spot" in plan
