"""What the market shows, and what may be sold: nothing about anybody (contract 14.5)."""

from __future__ import annotations

import csv
import io
import random
import uuid
from collections.abc import Iterable
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import text

from app.core import clock
from app.db.session import SessionLocal, engine
from app.models import Base, Listing, MarketFact, MarketGroup, MarketMonth, Provider, SearchFact
from app.services import insights, market, products, searches
from app.services.insights import Group, hide_small
from tests.conftest import requires_db
from tests.world import ALEPPO, Person, World, in_minutes, ok, refused

EXPORT = "/admin/insights/export"
MONTH = date(2026, 11, 1)
WHOLE = {"from": "2026-11-01", "to": "2026-11-30"}


def _finish(world: World | None = None) -> None:
    """Everything the worker does for these figures."""
    with SessionLocal() as db:
        while products.count_titles(db):
            pass
        while market.write_facts(db):
            pass
        market.close_months(db)


# --- One row per offer --------------------------------------------------------
@requires_db
def test_what_is_written_when_an_offer_ends(world: World, travel) -> None:
    ahmad = world.person("أحمد")
    shop = ahmad.open_shop(kind="grocery")
    today = clock.today()
    offer = ahmad.sell(
        shop["id"],
        title="زعتر سامية 0944123456",
        description="من عند أبو محمد",
        category="pantry",
        unit_label="كيس من عند أبو محمد",
        quantity=10,
        pickup_end=in_minutes(120),
        expiry_date=str(today + timedelta(days=9)),
        expiry_class="best_before",
    )
    hour = clock.utcnow().astimezone(clock.LOCAL_TZ).hour
    travel(minutes=30)
    world.deal(ahmad, offer, world.person(), quantity=4)
    travel(minutes=20)
    world.deal(ahmad, offer, world.person(), quantity=3)
    cancelled = world.person()
    ok(cancelled.act(cancelled.claim(offer, 2), "cancel"))
    travel(minutes=70)
    _finish()
    with SessionLocal() as db:
        assert db.query(MarketFact).count() == 0, "a late proof may still arrive"
    travel(minutes=11)
    _finish()
    _finish()
    with SessionLocal() as db:
        fact = db.query(MarketFact).one()
        assert (fact.day, fact.hour) == (today, hour)
        assert (fact.governorate, fact.provider_kind, fact.category) == (
            "SY-DI",
            "grocery",
            "pantry",
        )
        assert (fact.offer_type, fact.price, fact.original_price, fact.discount_percent) == (
            "sale",
            Decimal("50.00"),
            Decimal("100.00"),
            50,
        )
        assert (fact.quantity, fact.handed, fact.handovers) == (10, 7, 2)
        assert (fact.minutes_to_first, fact.minutes_to_last) == (30, 50)
        assert (fact.unit, fact.days_to_expiry) == ("كيس", 9)


@requires_db
def test_a_disputed_handover_is_no_handover(world: World, travel) -> None:
    giver, receiver, _, claim = world.agreed()
    ok(giver.finish(claim, "attest"))
    ok(receiver.act(claim, "confirm", {"agree": False}))
    travel(hours=5)
    _finish()
    with SessionLocal() as db:
        fact = db.query(MarketFact).one()
        assert (fact.handovers, fact.handed, fact.quantity) == (0, 0, 1)


@requires_db
def test_an_offer_that_was_counted_stays_ended(world: World, travel) -> None:
    ahmad = world.person("أحمد")
    offer = ahmad.sell(ahmad.open_shop()["id"], pickup_end=in_minutes(60))
    travel(minutes=65)
    later = {"pickup_end": in_minutes(300)}
    path = f"/listings/{offer['id']}"
    assert ok(ahmad.request("PATCH", path, json=later))["status"] == "active", "not yet counted"
    travel(minutes=320)
    _finish()
    answer = ahmad.request("PATCH", path, json={"pickup_end": in_minutes(300)})
    assert refused(answer, "LISTING_CLOSED") == {"status": "expired"}
    answer = ahmad.request("PUT", f"{path}/stock", json={"quantity_available": 9})
    refused(answer, "LISTING_CLOSED")


# --- Searches -----------------------------------------------------------------
@requires_db
def test_searches_are_counted_without_anybody(world: World) -> None:
    searches._counts.clear()
    ahmad = world.person("أحمد")
    ahmad.sell(ahmad.open_shop()["id"], title="خبز صاج")
    here, there = {"lat": 33.5138, "lng": 36.2765}, {"lat": ALEPPO[0], "lng": ALEPPO[1]}
    for params in (
        {**here, "q": "خبز"},
        {**here, "q": "الخُبز"},
        {**here, "q": "مكدوس"},
        {**there, "q": "خبز"},  # there is some, but 300 km away
        {"governorate": "SY-HM", "q": "مكدوس"},
        {**here, "q": "سامية 0944123456"},
        {**here, "q": "09 44 12 34"},
        {**here, "q": "؟؟"},
        here,
    ):
        ok(world.look("/listings", params=params))
    page = ok(world.look("/listings", params={**here, "q": "خبز", "limit": 1}))
    assert page["next_cursor"] is None
    with SessionLocal() as db:
        assert db.query(SearchFact).count() == 0, "nobody waits for this"
        assert searches.write(db) == 4
        assert searches.write(db) == 0
        found = {(f.governorate, f.words): (f.asked, f.unmet) for f in db.query(SearchFact)}
    assert found == {
        ("SY-DI", "خبز"): (3, 0),
        ("SY-DI", "مكدوس"): (1, 1),
        ("SY-HL", "خبز"): (1, 1),
        ("SY-HM", "مكدوس"): (1, 1),
    }
    ok(world.look("/listings", params={**here, "q": "مكدوس"}))
    with SessionLocal() as db:
        searches.write(db)
        row = db.query(SearchFact).filter_by(governorate="SY-DI", words="مكدوس").one()
        assert (row.asked, row.unmet) == (2, 2), "added to the same day"


@requires_db
def test_the_server_writes_them_when_it_stops(world: World) -> None:
    from fastapi.testclient import TestClient

    from app.main import app

    searches._counts.clear()
    with TestClient(app) as running:
        ok(World(running).look("/listings", params={"q": "مكدوس"}))
    with SessionLocal() as db:
        assert db.query(SearchFact).one().words == "مكدوس"


def test_the_memory_for_searches_is_bounded(monkeypatch) -> None:
    searches._counts.clear()
    monkeypatch.setattr(searches, "MOST", 3)
    for word in ("خبز", "جبنة", "زيت", "تمر", "خبز"):
        searches.note(word, None, found=True)
    assert sorted(count[0] for count in searches._counts.values()) == [1, 1, 2]
    searches._counts.clear()


# --- For administrators -------------------------------------------------------
@requires_db
def test_the_screen_of_the_running_month(world: World, travel) -> None:
    searches._counts.clear()
    ahmad, layla, admin = world.person("أحمد"), world.person("ليلى"), world.admin()
    shop = ahmad.open_shop()
    made = ok(
        admin.post(
            "/admin/products", {"name_ar": "صمون", "name_en": "Samoon", "category": "bread"}
        ),
        201,
    )
    made.pop("active")
    day = clock.today()
    hour = clock.utcnow().astimezone(clock.LOCAL_TZ).hour
    for price in ("40", "50"):
        listing = ahmad.sell(shop["id"], title="صمون", price=price, quantity=10)
        world.deal(ahmad, listing, world.person(), quantity=3)
    meal = layla.share(lat=ALEPPO[0], lng=ALEPPO[1])
    world.deal(layla, meal, world.person())
    ok(world.look("/listings", params={"q": "مكدوس", "governorate": "SY-HL"}))
    travel(hours=6)
    _finish()
    with SessionLocal() as db:
        searches.write(db)

    # Anything published and over in between midnight and now is on one of two days.
    span = {"from": str(day - timedelta(days=1)), "to": str(day + timedelta(days=1))}
    shown = admin.get("/admin/insights", **span)
    assert shown["rows"] == 3
    assert shown["products"] == [
        {
            "product": made,
            "category": "bread",
            "offers": 2,
            "handovers": 2,
            "quantity": 20,
            "handed": 6,
            "average_price": "45.00",
            "average_discount": 55,
        },
        {
            "product": None,
            "category": "cooked",
            "offers": 1,
            "handovers": 1,
            "quantity": 1,
            "handed": 1,
            "average_price": None,
            "average_discount": None,
        },
    ]
    assert shown["unmet_searches"] == [
        {"words": "مكدوس", "governorate": "SY-HL", "asked": 1, "unmet": 1}
    ]
    assert shown["by_day"] == [
        {"day": str(day), "offers": 3, "free_offers": 1, "quantity": 21, "handed": 7}
    ]
    assert [(a["governorate"], a["offers"], a["handed"]) for a in shown["by_area"]] == [
        ("SY-DI", 2, 6),
        ("SY-HL", 1, 1),
    ]
    assert shown["by_area"][0]["area"]["name_ar"]
    assert shown["by_hour"] == [{"hour": hour, "offers": 3, "handovers": 3}]
    assert admin.get("/admin/insights", **span, governorate="SY-HL")["rows"] == 1
    only = admin.get("/admin/insights", **span, category="bread")
    assert only["rows"] == 2 and len(only["products"]) == 1

    # The export of the same days has nothing yet: the month is not over.
    answer = admin.request("GET", EXPORT, params={**span, "group": "product"})
    assert refused(answer, "VALIDATION_ERROR")["field"] == "from"
    backwards = {"from": span["to"], "to": span["from"]}
    refused(admin.request("GET", "/admin/insights", params=backwards), "VALIDATION_ERROR")


# --- Item 35: small groups ----------------------------------------------------
class Market:
    """A past month, written straight into the tables: givers, offers, handovers."""

    def __init__(self, world: World) -> None:
        self.world = world
        owner = world.person("نموذج")
        self.template = uuid.UUID(owner.sell(owner.open_shop()["id"])["id"])
        self.taker = world.person("سامية")
        self.providers: dict[str, uuid.UUID] = {}
        _run(
            "UPDATE listings SET status = 'expired', created_at = '2026-10-05T09:00Z',"
            " pickup_start = '2026-10-05T09:00Z', pickup_end = '2026-10-05T12:00Z'"
        )

    def giver(self, name: str) -> uuid.UUID:
        if name not in self.providers:
            self.providers[name] = uuid.UUID(
                self.world.person(name).open_shop(name=f"محل {name}")["id"]
            )
        return self.providers[name]

    def add(
        self, giver: str, handovers: int, *, quantity: int = 1, day: int = 10, **columns: Any
    ) -> uuid.UUID:
        """One offer of that month, with so many handovers of ``quantity`` each."""
        provider_id = self.giver(giver)
        published = clock.start_of_day(MONTH.replace(day=day)) + timedelta(hours=9)
        ended = published + timedelta(hours=5)
        with SessionLocal() as db:
            old = db.get_one(Listing, self.template)
            skip = {"id", "search", "idempotency_key"}
            values = {
                c.key: getattr(old, c.key) for c in Listing.__table__.columns if c.key not in skip
            }
            values |= {"provider_id": provider_id, "created_at": published}
            values |= {"pickup_start": published, "pickup_end": ended, "fact_written": False}
            values |= {
                "qty_total": max(handovers * quantity, 1),
                "qty_handed": handovers * quantity,
            }
            row = Listing(**values | columns)
            db.add(row)
            db.commit()
            listing_id = row.id
        for minute in range(handovers):
            self.hand_over(listing_id, published + timedelta(minutes=minute + 1), quantity)
        return listing_id

    def hand_over(self, listing_id: uuid.UUID, moment: Any, quantity: int = 1) -> None:
        _run(
            "INSERT INTO claims (id, record_no, listing_id, provider_id, claimant_id, is_free,"
            " quantity, state, created_at, completed_at, method, strength, no_show_excused,"
            " receiver_phone_shared, tap_used, type_fails, code_fails, counted)"
            " SELECT :id, :no, id, provider_id, :taker, false, :quantity, 'completed', :at, :at,"
            " 'qr', 4, false, false, false, 0, 0, true FROM listings WHERE id = :listing",
            id=uuid.uuid4(),
            no=uuid.uuid4().hex[:11],
            listing=listing_id,
            taker=self.taker.id,
            quantity=quantity,
            at=moment,
        )


def _run(statement: str, **values: Any) -> None:
    with engine.begin() as connection:
        connection.execute(text(statement), values)


@pytest.fixture
def past(world: World) -> Market:
    return Market(world)


def _export(admin: Person, group: str, **span: str) -> list[dict[str, str]]:
    answer = admin.request("GET", EXPORT, params={**WHOLE, **span, "group": group})
    assert answer.status_code == 200, answer.text
    assert answer.headers["content-type"] == "text/csv; charset=utf-8"
    assert "attachment" in answer.headers["content-disposition"]
    return list(csv.DictReader(io.StringIO(answer.content.decode("utf-8-sig"))))


FIGURES = ("offers", "handovers", "quantity_offered", "quantity_handed_over", "givers_at_least")


def _figures(row: dict[str, str]) -> tuple[str, ...]:
    return tuple(row[name] for name in FIGURES)


@requires_db
def test_a_group_of_four_givers_shows_only_other(world: World, past: Market) -> None:
    for name in ("أ", "ب", "ج", "د", "ه", "و"):
        past.add(name, 4)
    for name in ("ز", "ح", "ط", "ي"):
        past.add(name, 5, category="sweets", quantity=2)
    _finish()
    admin = world.admin()
    rows = _export(admin, "category")
    assert [row["category"] for row in rows] == ["other"], "bread had to join it"
    assert _figures(rows[0]) == ("10", "40", "60", "60", "5")
    # Neither product names nor areas nor days say more about the four.
    products = _export(admin, "product")
    assert [(row["category"], *_figures(row)) for row in products] == [
        ("other", *_figures(rows[0]))
    ]
    for group in ("area", "day"):
        rows = _export(admin, group)
        assert len(rows) == 1 and _figures(rows[0]) == ("10", "40", "60", "60", "10")


@requires_db
def test_with_enough_others_the_rest_is_shown_too(world: World, past: Market) -> None:
    for name in ("أ", "ب", "ج", "د", "ه", "و"):
        for category in ("bread", "sweets", "fruit"):
            past.add(name, {"bread": 9, "sweets": 6, "fruit": 3}[category], category=category)
    past.add("ز", 3, category="fish", quantity=50)
    _finish()
    rows = {row["category"]: row for row in _export(world.admin(), "category")}
    # 3 handovers of 150 fish belong to one giver. Even all others together would leave more
    # than half of the quantity with that giver, so nothing at all can be shown.
    assert set(rows) == {"other"} and _figures(rows["other"]) == ("",) * 5


@requires_db
def test_the_smallest_row_joins_until_the_rest_is_safe(world: World, past: Market) -> None:
    for name in ("أ", "ب", "ج", "د", "ه", "و"):
        for category, handovers in (("bread", 9), ("sweets", 6), ("fruit", 3)):
            past.add(name, handovers, category=category, quantity=3)
    past.add("ز", 2, category="fish", quantity=5)
    _finish()
    rows = {row["category"]: row for row in _export(world.admin(), "category")}
    assert set(rows) == {"bread", "sweets", "other"}, "fruit and fish"
    assert _figures(rows["bread"]) == ("10", "50", "160", "160", "5")
    assert _figures(rows["other"]) == ("10", "20", "60", "60", "5")


@requires_db
def test_two_exports_of_a_month_are_the_same_for_ever(world: World, past: Market) -> None:
    for name in ("أ", "ب", "ج", "د", "ه", "و"):
        listing = past.add(name, 4)
    _finish()
    admin = world.admin()
    first = {group: _export(admin, group) for group in ("product", "category", "area", "day")}
    # A late proof, a settled dispute, an account that goes, a shop that moves.
    past.hand_over(listing, clock.start_of_day(MONTH.replace(day=11)), 5)
    _run("UPDATE claims SET counted = false, disputed_at = now() WHERE listing_id <> :i", i=listing)
    _run("UPDATE listings SET category = 'sweets', area_ar = 'غيرها'")
    _finish()
    for group, rows in first.items():
        assert _export(admin, group) == rows
        # A longer range holds the same month unchanged, and nothing of the open one.
        longer = _export(admin, group, **{"from": "2026-10-01", "to": "2026-12-15"})
        assert [row for row in longer if row["month"] == "2026-11"] == rows
        assert {row["month"] for row in longer} <= {"2026-10", "2026-11"}


@requires_db
@pytest.mark.parametrize(
    "span",
    [
        {"from": "2026-11-02", "to": "2026-11-30"},
        {"from": "2026-11-01", "to": "2026-11-29"},
        {"from": "2026-11-10", "to": "2026-11-10"},
    ],
)
def test_part_of_a_month_cannot_be_asked_for(world: World, past: Market, span) -> None:
    for name in ("أ", "ب", "ج", "د", "ه"):
        past.add(name, 4)
    _finish()
    admin = world.admin()
    assert _export(admin, "day")
    answer = admin.request("GET", EXPORT, params={**span, "group": "day"})
    assert refused(answer, "VALIDATION_ERROR")["field"] == "from"


@requires_db
def test_a_month_closes_when_its_last_offer_has_ended(world: World, past: Market) -> None:
    for name in ("أ", "ب", "ج", "د", "ه"):
        past.add(name, 4)
    late = past.add("و", 2)
    _run("UPDATE listings SET pickup_end = :end WHERE id = :i", end=in_minutes(30), i=late)
    _finish()
    with SessionLocal() as db:
        assert [m.month for m in db.query(MarketMonth)] == [date(2026, 10, 1)]
    _run("UPDATE listings SET pickup_end = :end WHERE id = :i", end=in_minutes(-30), i=late)
    _finish()
    with SessionLocal() as db:
        closed = {m.month for m in db.query(MarketMonth)}
        assert MONTH in closed
        assert clock.today().replace(day=1) not in closed, "never the running one"
        # The two ways of counting agree.
        groups = db.query(MarketGroup).filter_by(month=MONTH, grouping="day")
        facts = db.query(MarketFact).filter(
            MarketFact.day >= MONTH, MarketFact.day < date(2026, 12, 1)
        )
        assert sum(g.handovers for g in groups) == sum(f.handovers for f in facts) == 22


@requires_db
def test_one_person_with_five_shops_is_one_giver(world: World, past: Market) -> None:
    owner = world.person("أحمد")
    for number in range(5):
        shop = owner.open_shop(name=f"فرع {number}")
        past.providers[f"فرع {number}"] = uuid.UUID(shop["id"])
        past.add(f"فرع {number}", 5)
    _finish()
    rows = _export(world.admin(), "category")
    assert [(row["category"], *_figures(row)) for row in rows] == [("other", *[""] * 5)]


@requires_db
def test_prices_need_five_who_sold(world: World, past: Market) -> None:
    free: dict[str, Any] = {
        "offer_type": "free",
        "price": None,
        "original_price": None,
        "discount_percent": None,
    }
    names = ("أ", "ب", "ج", "د", "ه", "و")
    for number, name in enumerate(names):
        past.add(name, 4, price=Decimal(10 * (number + 1)), discount_percent=50 + number)
        past.add(name, 4, category="sweets", **({} if number < 4 else free))
        past.add(name, 4, category="fruit")
    for _ in range(9):
        past.add("أ", 0, category="fruit", price=Decimal(5))
    for name in names:
        for _ in range(3):
            past.add(name, 0, category="fruit", **free)
    _finish()
    rows = {row["category"]: row for row in _export(world.admin(), "category")}
    average = {
        name: (row["average_price"], row["average_discount_percent"]) for name, row in rows.items()
    }
    assert average == {
        "bread": ("35.00", "53"),
        "sweets": ("", ""),  # four sold, two gave
        "fruit": ("", ""),  # ten of the fifteen prices are those of one shop
    }


@requires_db
def test_product_names_stay_text_in_a_spreadsheet(world: World, past: Market) -> None:
    admin = world.admin()
    body = {"name_ar": "=HYPERLINK(1)", "name_en": "@x", "category": "bread"}
    made = ok(admin.post("/admin/products", body), 201)
    for name in ("أ", "ب", "ج", "د", "ه"):
        past.add(name, 4, product_id=uuid.UUID(made["id"]), product_chosen=True)
        past.add(name, 4)
    _finish()
    rows = _export(admin, "product")
    assert [(row["name_ar"], row["name_en"]) for row in rows] == [
        ("'=HYPERLINK(1)", "'@x"),
        ("other", ""),
    ]
    log = admin.get("/admin/audit")["items"][0]
    assert (log["action"], log["note"]) == ("market_export", "product 2026-11-01 2026-11-30")


# --- Item 35: whatever the market looks like ----------------------------------
def _random_groups(dice: random.Random) -> list[tuple[list[str], dict[str, list[int]]]]:
    """Rows with, for every giver in them: offers, handovers, quantity, handed, priced."""
    givers = [f"g{n}" for n in range(dice.choice((3, 6, 12, 40)))]
    rows = []
    for number in range(dice.randint(1, 8)):
        shares = {}
        for giver in dice.sample(givers, dice.randint(1, len(givers))):
            offers = dice.randint(1, 4)
            handovers = dice.choice((0, 1, 2, 5, 30))
            handed = handovers * dice.choice((1, 1, 1, 200))
            priced = dice.randint(0, offers)
            shares[giver] = [offers, handovers, handed + dice.randint(0, 9), handed, priced]
        rows.append(([f"row {number}"], shares))
    return rows


def _added(shares: Iterable[dict[str, list[int]]]) -> Group:
    """The figures of these rows together, with the true givers and shares."""
    total: dict[str, list[int]] = {}
    for one in shares:
        for giver, figures in one.items():
            total[giver] = [a + b for a, b in zip(total.get(giver, [0] * 5), figures, strict=True)]
    columns = list(zip(*total.values(), strict=True))
    names = ("offers", "handovers", "quantity", "handed", "priced")
    values: dict[str, Any] = {n: sum(c) for n, c in zip(names, columns, strict=True)}
    values |= {f"top_{n}": max(c) for n, c in zip(names, columns, strict=True)}
    sellers = sum(1 for figures in total.values() if figures[4])
    return Group(givers=len(total), sellers=sellers, **values)


def test_nothing_shown_and_no_difference_of_it_stands_on_few() -> None:
    """Whoever has the total can take away every row shown. What is left is the rest, and it
    must stand on enough givers as well; if it cannot, there must be no row to take away."""
    dice = random.Random(20261230)  # noqa: S311 - the same markets every time
    shown_at_all = folded = blank = 0
    for _ in range(3000):
        rows = _random_groups(dice)
        by_name = {names[0]: shares for names, shares in rows}
        always = _added([rows.pop()[1]]) if len(rows) > 1 and dice.random() < 0.3 else None
        shown, rest = hide_small([(names, _added([shares])) for names, shares in rows], always)
        names_shown = {names[0] for names, _ in shown}
        for name in names_shown:
            assert _added([by_name[name]]).safe
        left = [shares for name, shares in by_name.items() if name not in names_shown]
        if rest is None:
            assert not left
        elif rest.safe:
            true = _added(left)
            assert true.safe, "the careful estimate was not careful enough"
            assert (true.handovers, true.handed) == (rest.handovers, rest.handed)
            assert rest.givers <= true.givers
            assert true.price_is_safe or not rest.price_is_safe
            folded += 1
        else:
            assert not shown, "or the rest could be found by subtracting"
            blank += 1
        shown_at_all += bool(shown)
    assert min(shown_at_all, folded, blank) > 100, "all three kinds were tried"


_Cells = dict[tuple[str, str], dict[str, list[int]]]  # category and product: givers


def _offers_behind(cells: _Cells, rows: list[tuple[list[str], Group]]) -> list[frozenset[Any]]:
    """For every row with figures: which cells it adds up."""
    found = []
    for names, figures in rows:
        product = names[1] if len(names) > 1 else ""
        named = {tuple(other[:2]) for other, _ in rows}
        if names[0] == "other":
            categories = {other[0] for other, _ in rows}
            behind = {cell for cell in cells if cell[0] not in categories}
        elif product in ("", "other"):
            behind = {cell for cell in cells if cell[0] == names[0] and cell not in named}
        else:
            behind = {(names[0], product)}
        if figures.safe:
            assert figures.handovers == _added([cells[cell] for cell in behind]).handovers
            found.append(frozenset(behind))
    return found


def _found_by_subtracting(cells: _Cells, published: set[frozenset[Any]]) -> int:
    """How many groups that stand on few givers somebody with these figures can work out.
    The sets lie inside each other, so it is each of them without the ones inside it."""
    if _added(cells.values()).safe:  # the files by day and by area add up to the month
        published = published | {frozenset(cells)}
    found = 0
    for one in published:
        within = [other for other in published if other < one]
        assert all(a <= b or b <= a or not a & b for a in within for b in within)
        left = one.difference(*within)
        found += bool(left) and not _added([cells[cell] for cell in left]).safe
    return found


def test_the_exports_by_product_and_by_category_hide_together() -> None:
    dice = random.Random(35)  # noqa: S311
    found = found_if_careless = 0
    for _ in range(3000):
        cells: _Cells = {}
        for number in range(dice.randint(1, 5)):
            for names, shares in _random_groups(dice)[: dice.randint(1, 4)]:
                cells[f"c{number}", names[0]] = shares
        categories = sorted({cell[0] for cell in cells})
        # In some categories the first product stands for all offers without one.
        unknown = {c: "row 0" for c in categories if dice.random() < 0.4}
        by_category = [
            ([c], _added([cells[cell] for cell in cells if cell[0] == c])) for c in categories
        ]
        products: dict[str, list[tuple[list[str], Group]]] = {c: [] for c in categories}
        for (category, name), shares in cells.items():
            if unknown.get(category) != name:
                products[category].append(([category, name, ""], _added([shares])))
        rest = {c: _added([cells[c, name]]) for c, name in unknown.items()}
        one_file = set(_offers_behind(cells, insights.listed(by_category, ["other"])))
        other_file = insights.inside_categories(by_category, products, rest)
        found += _found_by_subtracting(cells, one_file | set(_offers_behind(cells, other_file)))
        # The control: products listed without looking at what the other file hides.
        careless = [
            row
            for c in categories
            for row in insights.listed(products[c], [c, "other", ""], rest.get(c))
        ]
        found_if_careless += _found_by_subtracting(
            cells, one_file | set(_offers_behind(cells, careless))
        )
    assert (found, found_if_careless > 10) == (0, True)


# --- Item 35: the tables ------------------------------------------------------
@requires_db
def test_the_tables_have_no_place_for_anybody() -> None:
    allowed = {
        MarketFact: "id day hour governorate area_ar area_en provider_kind category product_id"
        " offer_type price original_price discount_percent unit quantity handed handovers"
        " minutes_to_first minutes_to_last days_to_expiry",
        SearchFact: "id day governorate words asked unmet",
        MarketGroup: "id month grouping category product_id governorate area_ar area_en day offers"
        " handovers quantity handed priced price_total discount_total givers sellers top_offers"
        " top_handovers top_quantity top_handed top_priced",
    }
    with engine.connect() as connection:
        for model, names in allowed.items():
            table = model.__tablename__
            columns = connection.execute(
                text(
                    "SELECT column_name, data_type FROM information_schema.columns"
                    " WHERE table_name = :t AND table_schema = 'public'"
                ),
                {"t": table},
            ).all()
            assert {row.column_name for row in columns} == set(names.split()), table
            ids = {row.column_name for row in columns if row.data_type == "uuid"}
            assert ids <= {"product_id"}
            keys = connection.execute(
                text(
                    "SELECT confrelid::regclass::text FROM pg_constraint"
                    " WHERE contype = 'f' AND conrelid = CAST(:t AS regclass)"
                ),
                {"t": table},
            ).scalars()
            assert set(keys) <= {"products"}
    for table in Base.metadata.sorted_tables:
        if table.name.startswith(("market_", "search_")):
            assert table.name in {m.__tablename__ for m in allowed} | {"market_months"}


@requires_db
def test_nobody_can_be_found_in_the_file_or_the_facts(world: World, past: Market) -> None:
    names = [f"محل {n}" for n in range(7)]
    for number, name in enumerate(names):
        past.add(name, 4, day=5 + number, title=f"كعك {name} 0944123456", unit_label=name)
    _finish()
    admin = world.admin()
    files = "".join(
        admin.request("GET", EXPORT, params={**WHOLE, "group": group}).text
        for group in ("product", "category", "area", "day")
    )
    with SessionLocal() as db:
        for table in ("market_facts", "market_groups"):
            files += str(db.execute(text(f"SELECT * FROM {table}")).all())  # noqa: S608
        secrets = {str(i) for i in db.scalars(text("SELECT id::text FROM listings"))}
        for provider in db.query(Provider):
            secrets |= {str(provider.id), str(provider.owner_id), str(provider.lat)}
    secrets |= {*names, "0944123456", past.taker.phone, str(past.taker.id), "سامية"}
    assert len(files) > 1000
    assert not [secret for secret in secrets if secret in files]
