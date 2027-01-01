"""What people call things becomes a fixed list (contract 14.4)."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import text

from app.db.session import SessionLocal, engine
from app.models import Listing, ProductName
from app.services import market, products
from tests.conftest import requires_db
from tests.world import Person, World, ok, refused

pytestmark = requires_db
API = "/api/v1/products"


def _work() -> None:
    """What the worker does with titles, until nothing is left to do."""
    with SessionLocal() as db:
        while products.count_titles(db):
            pass
        while products.carry_over(db):
            pass


def _names(admin: Person, **filters: Any) -> dict[str, tuple[int, int]]:
    rows = admin.get("/admin/product-names", **filters)["items"]
    return {row["text"]: (row["uses"], row["givers"]) for row in rows}


def _product(admin: Person, name_ar: str = "خبز عربي", **fields: Any) -> dict[str, Any]:
    body = {"name_ar": name_ar, "name_en": "Arabic bread", "category": "bread", **fields}
    made: dict[str, Any] = ok(admin.post("/admin/products", body), 201)
    return made


# --- Item 34 ------------------------------------------------------------------
def test_a_typed_title_becomes_a_product(world: World) -> None:
    admin = world.admin()
    ahmad, samer = world.person("أحمد"), world.person("سامر")
    first, second = ahmad.open_shop(), samer.open_shop(name="فرن تاني")
    old = [
        ahmad.sell(first["id"], title="خبز مرقوق"),
        ahmad.sell(first["id"], title="الخبز المرقوق"),
        samer.sell(second["id"], title="خُبز  مرقوق"),
    ]
    samer.sell(second["id"], title="صمون")
    assert _names(admin) == {}, "publishing never waits for this"
    _work()
    assert _names(admin) == {"خبز مرقوق": (3, 2), "صمون": (1, 1)}
    assert ok(world.client.get(API, params={"q": "خبز"})) == [], "a raw name is never suggested"

    name = admin.get("/admin/product-names", q="مرقوق")["items"][0]
    assert (name["state"], name["product"], name["similar"]) == ("new", None, [])
    made = _product(
        admin, "خبز مرقوق", name_en="Markouk", unit_label="ربطة", from_name_id=name["id"]
    )
    assert made.pop("active") is True
    assert ok(world.client.get(API, params={"q": "مرق"})) == [made]
    assert ok(world.client.get(API, params={"q": "mark"})) == [made]
    _work()
    for listing in old:
        shown = ok(world.look(f"/listings/{listing['id']}"))
        assert shown["product_id"] == made["id"]
        assert shown["title"] == listing["title"], "exactly as it was typed"
    linked = admin.get("/admin/product-names", state="linked")["items"]
    assert [(row["text"], row["product"]) for row in linked] == [("خبز مرقوق", made)]
    assert _names(admin) == {"صمون": (1, 1)}

    # From now on without an administrator, and at once when the giver chooses it.
    typed = ahmad.sell(first["id"], title="خبز المرقوق")
    chosen = ahmad.sell(first["id"], title="خبز رقيق طازة", product_id=made["id"])
    assert (typed["product_id"], chosen["product_id"]) == (None, made["id"])
    _work()
    assert ahmad.get(f"/listings/{typed['id']}")["product_id"] == made["id"]


def test_past_offers_are_carried_over_in_batches(world: World) -> None:
    ahmad, admin = world.person("أحمد"), world.admin()
    shop = ahmad.open_shop()
    for _ in range(5):
        ahmad.sell(shop["id"], title="صمون")
    with engine.begin() as connection:  # one of them long over
        connection.execute(
            text(
                "UPDATE listings SET status = 'expired' WHERE id = (SELECT min(id::text)::uuid FROM listings)"
            )
        )
    _work()
    made = _product(admin, "صمون", name_en="Samoon")
    with SessionLocal() as db:
        rounds = 0
        while products.carry_over(db, limit=2):
            rounds += 1
        assert rounds == 3
        assert {str(row.product_id) for row in db.query(Listing)} == {made["id"]}


def test_a_product_the_giver_chose_is_never_overwritten(world: World) -> None:
    ahmad, admin = world.person("أحمد"), world.admin()
    shop = ahmad.open_shop()
    special, plain = _product(admin, "خبز نخالة", name_en="Bran"), _product(admin)
    mine = ahmad.sell(shop["id"], title="خبز اليوم", product_id=special["id"])
    other = ahmad.sell(shop["id"], title="خبز اليوم")
    _work()
    name = admin.get("/admin/product-names", q="اليوم")["items"][0]
    ok(admin.post(f"/admin/product-names/{name['id']}/link", {"product_id": plain["id"]}))
    _work()
    got = [ahmad.get(f"/listings/{one['id']}")["product_id"] for one in (mine, other)]
    assert got == [special["id"], plain["id"]]
    # Linked elsewhere, then to nothing at all: the plain one follows, the chosen one stays.
    ok(admin.post(f"/admin/product-names/{name['id']}/link", {"product_id": special["id"]}))
    _work()
    assert ahmad.get(f"/listings/{other['id']}")["product_id"] == special["id"]
    row = ok(admin.post(f"/admin/product-names/{name['id']}/ignore"))
    assert (row["state"], row["product"]) == ("ignored", None)
    _work()
    got = [ahmad.get(f"/listings/{one['id']}")["product_id"] for one in (mine, other)]
    assert got == [special["id"], None]


# --- Counting -----------------------------------------------------------------
def test_each_offer_counts_once_under_its_present_title(world: World) -> None:
    ahmad, admin = world.person("أحمد"), world.admin()
    shop = ahmad.open_shop()
    one, two = (ahmad.sell(shop["id"], title="كعك") for _ in range(2))
    for _ in range(3):
        _work()
    assert _names(admin) == {"كعك": (2, 1)}
    path = f"/listings/{one['id']}"
    ok(ahmad.request("PATCH", path, json={"title": "كعك بسمسم"}))
    ok(ahmad.request("PATCH", path, json={"description": "طازة"}))
    _work()
    assert _names(admin) == {"كعك": (1, 1), "كعك بسمسم": (1, 1)}
    ok(ahmad.request("PATCH", f"/listings/{two['id']}", json={"category": "sweets"}))
    _work()
    rows = admin.get("/admin/product-names")["items"]
    found = {(row["text"], row["category"], row["uses"], row["givers"]) for row in rows}
    assert found == {
        ("كعك بسمسم", "bread", 1, 1),
        ("كعك", "sweets", 1, 1),
        ("كعك", "bread", 0, 0),
    }


def test_no_phone_number_is_collected(world: World) -> None:
    ahmad, admin = world.person("أحمد"), world.admin()
    shop = ahmad.open_shop()
    for title in ("كعك 0944 123 456", "كعك ٠٩٤٤١٢٣٤٥٦", "كعك", "0944123456", "بيض 30 حبة"):
        ahmad.sell(shop["id"], title=title)
    _work()
    assert _names(admin) == {"كعك": (3, 1), "بيض 30 حبة": (1, 1)}
    with SessionLocal() as db:
        assert db.query(Listing).filter(~Listing.title_counted).count() == 0
        assert not [n for n in db.query(ProductName) if "944" in n.typed + n.key]


def test_every_offer_ever_made_is_counted(world: World) -> None:
    """Also those from before this existed: the column starts at false for them."""
    ahmad, admin = world.person("أحمد"), world.admin()
    shop = ahmad.open_shop()
    for number in range(7):
        ahmad.sell(shop["id"], title="كعك" if number % 2 else "صمون")
    with SessionLocal() as db:
        assert [products.count_titles(db, limit=3) for _ in range(4)] == [3, 3, 1, 0]
    assert _names(admin) == {"صمون": (4, 1), "كعك": (3, 1)}


def test_a_title_that_is_a_product_needs_nobody(world: World) -> None:
    ahmad, admin = world.person("أحمد"), world.admin()
    made = _product(admin)
    listing = ahmad.sell(ahmad.open_shop()["id"], title="الخبز العربي")
    same = ahmad.sell(listing["provider"]["id"], title="ARABIC  Bread")
    _work()
    for one in (listing, same):
        assert ahmad.get(f"/listings/{one['id']}")["product_id"] == made["id"]
    assert _names(admin) == {}


# --- The list -----------------------------------------------------------------
def test_suggestions(world: World) -> None:
    ahmad, admin = world.person("أحمد"), world.admin()
    shop = ahmad.open_shop()
    plain = _product(admin)
    saj = _product(admin, "خبز صاج", name_en="Saj")
    burger = _product(admin, "برغر خبز طري", name_en="Burger buns")
    cheese = _product(admin, "جبنة عكاوي", name_en="Akkawi", category="dairy_eggs")
    for _ in range(2):
        ahmad.sell(shop["id"], title="خبز صاج")
    _work()

    def ids(**params: Any) -> list[str]:
        return [row["id"] for row in ok(world.client.get(API, params=params))]

    assert ids(q="خبز") == [
        saj["id"],
        plain["id"],
        burger["id"],
    ], "beginnings first, then most used"
    assert ids(q="الخُبز ع") == [plain["id"]]
    assert ids(q="akk") == [cheese["id"]]
    assert ids()[0] == saj["id"] and len(ids()) == 4
    assert ids(category="dairy_eggs") == [cheese["id"]]
    assert len(ids(limit=2)) == 2
    assert ids(q="%") == []
    answer = world.client.get(API)
    assert answer.headers["cache-control"] == "max-age=300"

    gone = ok(admin.request("PATCH", f"/admin/products/{saj['id']}", json={"active": False}))
    assert gone["id"] == saj["id"] and saj["id"] not in ids()
    with_it = {"title": "خبز صاج", "product_id": saj["id"]}
    answer = ahmad.post("/listings", {**_body(shop["id"]), **with_it})
    assert refused(answer, "VALIDATION_ERROR")["field"] == "product_id"


def _body(provider_id: str) -> dict[str, Any]:
    from tests.world import offer

    return offer(provider_id)


def test_a_stopped_product_can_be_found_and_brought_back(world: World) -> None:
    admin = world.admin()
    names = ("خبز صاج", "خبز تنور", "كعك")
    bread = [
        ok(
            admin.post(
                "/admin/products", {"name_ar": name, "name_en": f"Bread {n}", "category": "bread"}
            ),
            201,
        )
        for n, name in enumerate(names)
    ]
    assert all(product["active"] for product in bread)
    path = f"/admin/products/{bread[0]['id']}"
    stopped = ok(admin.request("PATCH", path, json={"active": False}))
    assert stopped == bread[0] | {"active": False}

    def found(**filters: Any) -> list[str]:
        return [row["name_ar"] for row in admin.get("/admin/products", **filters)["items"]]

    assert found() == ["كعك", "خبز تنور", "خبز صاج"]
    assert found(active=False) == ["خبز صاج"]
    assert found(active=True, q="خبز") == ["خبز تنور"]
    assert found(category="sweets") == []
    first = admin.get("/admin/products", limit=2)
    rest = admin.get("/admin/products", limit=2, cursor=first["next_cursor"])
    assert [row["name_ar"] for row in rest["items"]] == ["خبز صاج"]
    assert rest["next_cursor"] is None

    ok(admin.request("PATCH", path, json={"active": True}))
    assert found(active=False) == []
    assert bread[0]["id"] in {row["id"] for row in world.person().get("/products", q="صاج")}


def test_two_products_cannot_have_one_name(world: World) -> None:
    admin = world.admin()
    first = _product(admin)
    body = {"name_ar": "الخبز العربيّ", "name_en": "Other", "category": "bread"}
    assert refused(admin.post("/admin/products", body), "VALIDATION_ERROR")["field"] == "name_ar"
    other = _product(admin, category="other_food")
    path = f"/admin/products/{other['id']}"
    refused(admin.request("PATCH", path, json={"category": "bread"}), "VALIDATION_ERROR")
    changed = ok(admin.request("PATCH", path, json={"name_ar": "كعك", "unit_label": "كيس"}))
    assert (changed["name_ar"], changed["unit_label"], changed["name_en"]) == (
        "كعك",
        "كيس",
        "Arabic bread",
    )
    assert ok(admin.request("PATCH", path, json={"unit_label": None}))["unit_label"] is None
    refused(admin.request("PATCH", path, json={"name_ar": None}), "VALIDATION_ERROR")
    assert first["id"] != other["id"]


def test_what_a_new_name_may_have_meant(world: World) -> None:
    ahmad, admin = world.person("أحمد"), world.admin()
    shop = ahmad.open_shop()
    made = _product(admin, "بقلاوة بالفستق الحلبي", name_en="Pistachio baklava", category="sweets")
    _product(admin)
    ahmad.sell(shop["id"], title="بقلاوة فستق اكسترا", category="sweets")
    ahmad.sell(shop["id"], title="شي ما بيشبه شي")
    _work()
    rows = admin.get("/admin/product-names")["items"]
    alike = {row["text"]: [p["id"] for p in row["similar"]] for row in rows}
    assert alike == {"بقلاوة فستق اكسترا": [made["id"]], "شي ما بيشبه شي": []}


def test_names_page_by_use(world: World) -> None:
    ahmad, admin = world.person("أحمد"), world.admin()
    shop = ahmad.open_shop()
    for number in range(6):
        for _ in range(1 + number % 3):
            ahmad.sell(shop["id"], title=f"صنف {'أبتثجح'[number]}")
    _work()
    seen: list[tuple[str, int]] = []
    cursor = None
    while True:
        page = admin.get("/admin/product-names", limit=2, cursor=cursor)
        seen += [(row["text"], row["uses"]) for row in page["items"]]
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert len(set(seen)) == 6
    assert [uses for _, uses in seen] == [3, 3, 2, 2, 1, 1]


# --- Only an administrator, and never somebody's own words ---------------------
def test_units_keep_a_word_from_the_list_and_nothing_else() -> None:
    kept = {
        "كيلو": "كيلو",
        "صندوق 12 كغ": "صندوق",
        "ربطة من عند أبو محمد 0944123456": "ربطة",
        "KG": "كيلو",
        "الصينية": "صينية",
        "عند أبو محمد": None,
        "0944123456": None,
        "": None,
    }
    assert {label: market.unit_word(label) for label in kept} == kept
    assert market.unit_word(None) is None
    assert market.unit_word("نص كيلو") is market.unit_word("half a kilo") is None


@pytest.mark.parametrize("action", ["link", "ignore"])
def test_unknown_names_are_not_found(world: World, action: str) -> None:
    admin = world.admin()
    made = _product(admin)
    path = f"/admin/product-names/{made['id']}/{action}"
    refused(admin.post(path, {"product_id": made["id"]}), "NOT_FOUND")
