"""Who somebody is dealing with: numbers that are hard to fake (contract 14.1)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import text

from app.core.config import settings
from app.db.session import SessionLocal, engine
from app.models import Claim, DealPair, Provider
from app.services import trust
from tests.conftest import requires_db
from tests.world import World, in_minutes, number_now, ok

pytestmark = requires_db
HERE = {"lat": 33.5138, "lng": 36.2765}


def _numbers(shown: dict[str, Any]) -> tuple[int, int, str]:
    return shown["deals"], shown["people"], shown["badge"]


def _provider_trust(world: World, provider_id: str) -> dict[str, Any]:
    shown: dict[str, Any] = ok(world.look(f"/providers/{provider_id}"))["trust"]
    return shown


def _recount() -> None:
    """Every stored number again from the claims, which are the truth."""
    with SessionLocal() as db:
        claims = db.query(Claim).filter(Claim.counted).all()
        pairs: dict[tuple[Any, Any], int] = {}
        for claim in claims:
            key = (claim.provider_id, claim.claimant_id)
            pairs[key] = pairs.get(key, 0) + 1
        assert {(p.provider_id, p.user_id): p.deals for p in db.query(DealPair)} == pairs
        for provider in db.query(Provider):
            mine = [n for (provider_id, _), n in pairs.items() if provider_id == provider.id]
            assert (provider.deals_count, provider.people_count) == (sum(mine), len(mine))
            last = [
                c.completed_at for c in claims if c.completed_at and c.provider_id == provider.id
            ]
            assert provider.last_deal_at == max(last, default=None)


# --- Item 29 ------------------------------------------------------------------
def test_fifty_handovers_between_two_accounts_are_one_person(world: World, monkeypatch) -> None:
    monkeypatch.setattr(settings, "free_cooldown_hours", 0)
    layla, samia = world.person("ليلى"), world.person("سامية")
    for person in (layla, samia):
        world.approve(person)
    for _ in range(25):
        world.deal(layla, layla.share(), samia)
        world.deal(samia, samia.share(), layla)
    mine = layla.get("/listings/mine", state="live")["items"][0]["provider"]
    assert mine["deals"] == 25, "a card counts what was given"
    given = _provider_trust(world, mine["id"])
    assert _numbers(given) == (25, 1, "new")
    assert given["verified"] is True, "and not even a verified pair becomes trusted"

    asking = samia.claim(layla.share())
    taker = layla.see(asking)["counterparty"]["trust"]
    assert _numbers(taker) == (50, 1, "new"), "both ways, and still one person"
    _recount()


def test_the_badge_grows_with_different_people(world: World, travel) -> None:
    owner = world.person("أحمد", proven="whatsapp")
    shop = owner.open_shop()
    bread = owner.sell(shop["id"])
    takers = [world.person() for _ in range(10)]
    badges = []
    for taker in takers:
        world.deal(owner, bread, taker)
        badges.append(_provider_trust(world, shop["id"])["badge"])
    assert badges == ["new"] * 2 + ["active"] * 8, "ten people, but nobody checked the shop"
    world.approve(owner, shop["id"])
    assert _numbers(_provider_trust(world, shop["id"])) == (10, 10, "trusted")

    # An upheld report takes it away for 180 days, and is taken back with the report.
    admin = world.admin()
    report = ok(
        takers[0].post(
            f"/listings/{bread['id']}/report", {"kind": "not_as_described", "note": "قديم"}
        ),
        201,
    )
    path = f"/admin/reports/{report['id']}"
    for status, badge in (
        ("reviewing", "trusted"),
        ("resolved", "active"),
        ("dismissed", "trusted"),
        ("resolved", "active"),
    ):
        ok(admin.request("PATCH", path, json={"status": status}))
        assert _provider_trust(world, shop["id"])["badge"] == badge, status
    travel(days=179)
    assert _provider_trust(world, shop["id"])["badge"] == "active"
    travel(days=2)
    assert _provider_trust(world, shop["id"])["badge"] == "trusted"


def test_a_report_against_a_taker_counts_against_the_taker_only(world: World) -> None:
    giver, taker, _, claim = world.agreed()
    ok(giver.finish(claim, "live_type", number=number_now(claim)))
    report = ok(giver.act(claim, "report", {"kind": "behaviour"}), 201)
    ok(
        world.admin().request(
            "PATCH", f"/admin/reports/{report['id']}", json={"status": "resolved"}
        )
    )
    with SessionLocal() as db:
        assert db.query(Provider).one().last_upheld_at is None
        assert set(trust._upheld_against(db, [taker.id, giver.id])) == {taker.id}


# --- What counts --------------------------------------------------------------
def test_an_attest_counts_once_the_other_side_agrees(world: World) -> None:
    giver, receiver, listing, claim = world.agreed()
    ok(giver.finish(claim, "attest"))
    shop = listing["provider"]["id"]
    assert _provider_trust(world, shop)["deals"] == 0
    ok(receiver.act(claim, "confirm", {"agree": True}))
    shown = _provider_trust(world, shop)
    assert (shown["deals"], shown["people"], shown["last_deal"]) == (1, 1, "week")
    _recount()


def test_a_dispute_counts_only_when_it_was_wrong(world: World) -> None:
    giver, receiver, listing, claim = world.agreed()
    ok(giver.finish(claim, "attest"))
    ok(receiver.act(claim, "confirm", {"agree": False}))
    shop = listing["provider"]["id"]
    admin = world.admin()
    report = admin.get("/admin/reports", kind="disputed_handover")["items"][0]
    deals = []
    for status in ("reviewing", "dismissed", "dismissed", "resolved", "resolved", "dismissed"):
        ok(admin.request("PATCH", f"/admin/reports/{report['id']}", json={"status": status}))
        deals.append(_provider_trust(world, shop)["deals"])
        _recount()
    assert deals == [0, 1, 1, 0, 0, 1], "and never twice"


def test_a_proof_after_a_dispute_does_not_count_twice(world: World) -> None:
    giver, _, listing, claim = world.agreed()
    ok(giver.finish(claim, "live_type", number=number_now(claim)))
    with SessionLocal() as db:
        row = db.query(Claim).one()
        trust.count(db, row)
        db.commit()
    assert _provider_trust(world, listing["provider"]["id"])["deals"] == 1
    _recount()


# --- The other fields ---------------------------------------------------------
def test_when_the_last_deal_was(world: World, travel) -> None:
    giver, _, listing, claim = world.agreed()
    shop = listing["provider"]["id"]
    seen = [_provider_trust(world, shop)["last_deal"]]
    ok(giver.finish(claim, "live_type", number=number_now(claim)))
    for days in (0, 8, 30):
        travel(days=days)
        seen.append(_provider_trust(world, shop)["last_deal"])
    assert seen == [None, "week", "month", "older"], "never the day itself"


def test_since_is_a_day_in_syria_and_nothing_finer(world: World) -> None:
    giver = world.person("ليلى")
    listing = giver.share()
    with engine.begin() as connection:
        connection.execute(text("UPDATE users SET created_at = '2026-03-01T21:30:17Z'"))
    shown = _provider_trust(world, listing["provider"]["id"])
    assert shown["since"] == "2026-03-01T21:00:00Z", "already the second of March there"


def test_whose_phone_is_confirmed(world: World) -> None:
    proven, unproven = world.person("أحمد", proven="whatsapp"), world.person("سعاد")
    own_number = proven.open_shop(phone=proven.phone)
    landline = proven.open_shop(phone="011 222 3344")
    other = unproven.open_shop(phone=unproven.phone)
    none = proven.open_shop()
    shown = [
        _provider_trust(world, shop["id"])["phone_confirmed"]
        for shop in (own_number, landline, other, none)
    ]
    assert shown == [True, False, False, False]
    home = proven.share()["provider"]["id"]
    assert _provider_trust(world, home)["phone_confirmed"] is True


# --- Where it is shown --------------------------------------------------------
def test_the_detail_of_an_offer_says_the_same_as_its_provider(world: World) -> None:
    owner = world.person("أحمد")
    shop = owner.open_shop()
    bread = owner.sell(shop["id"])
    world.deal(owner, bread, world.person())
    detail = ok(world.look(f"/listings/{bread['id']}"))
    assert detail["trust"] == _provider_trust(world, shop["id"])
    assert detail["trust"]["deals"] == detail["provider"]["deals"] == 1
    card = ok(world.look("/listings", params=HERE))["items"][0]
    assert "trust" not in card
    assert card["provider"]["deals"] == 1


def test_only_verified_businesses_on_request(world: World) -> None:
    owner = world.person("أحمد")
    known = owner.open_shop(name="فرن موثق")
    unknown = owner.open_shop(name="فرن جديد", lat=33.52, lng=36.28)
    first, second = owner.sell(known["id"]), owner.sell(unknown["id"])
    world.approve(owner, known["id"])
    for params in (
        HERE,
        {"governorate": "SY-DI"},
        {**HERE, "q": "خبز"},
        {**HERE, "sort": "newest"},
    ):
        every = ok(world.look("/listings", params=params))["items"]
        assert {i["id"]: i["provider"]["verified"] for i in every} == {
            first["id"]: True,
            second["id"]: False,
        }
        some = ok(world.look("/listings", params={**params, "verified": True}))
        assert [i["id"] for i in some["items"]] == [first["id"]], params
    later = owner.sell(known["id"], title="كعك")
    assert later["provider"]["verified"] is True, "new offers of a verified shop too"
    shown = ok(world.look("/listings", params={**HERE, "verified": True}))
    assert len(shown["items"]) == 2


def test_the_map_knows_the_mark_and_keeps_homes_nameless(world: World) -> None:
    owner, layla = world.person("أحمد"), world.person("ليلى")
    known, unknown = owner.open_shop(), owner.open_shop(name="آخر", lat=33.52, lng=36.28)
    for shop in (known, unknown):
        owner.sell(shop["id"])
    world.approve(owner, known["id"])
    world.approve(layla)
    ok(layla.request("PATCH", "/users/me", json={"alias": "أم الخير"}))
    layla.share(lat=33.505, lng=36.29)
    box = {"bbox": "36.2,33.4,36.4,33.6"}
    near = ok(world.look("/map", params={**box, "zoom": 14}))
    places = {(p["name"], p["verified"]) for p in near["places"]}
    assert places == {("فرن الحي", True), ("آخر", False), (None, False)}
    only = {**box, "verified": True}
    near = ok(world.look("/map", params={**only, "zoom": 14}))
    assert "فرن الحي" in {p["name"] for p in near["places"]}
    assert "آخر" not in {p["name"] for p in near["places"]}


def test_clusters_count_only_the_verified_on_request(world: World, monkeypatch) -> None:
    from app.services import map as offers_map

    offers_map.cache.clear()
    monkeypatch.setattr(offers_map, "MAX_PLACES", 0)
    owner = world.person("أحمد")
    known, unknown = owner.open_shop(), owner.open_shop(name="آخر", lat=33.52, lng=36.28)
    owner.sell(known["id"])
    owner.sell(unknown["id"])
    world.approve(owner, known["id"])
    box = {"bbox": "36.2,33.4,36.4,33.6", "zoom": 9}

    def counted(**more: Any) -> int:
        shown = ok(world.look("/map", params={**box, **more}))
        assert shown["mode"] == "clusters"
        return sum(cluster["count"] for cluster in shown["clusters"])

    # Both answers are kept for half a minute; one must not be given for the other.
    assert [counted(), counted(verified=True), counted()] == [2, 1, 2]


def test_no_shows_are_for_the_one_who_decides(world: World, travel) -> None:
    samia = world.person("سامية")
    for _ in range(2):
        giver = world.person("ليلى")
        claim = samia.claim(giver.share())
        ok(giver.act(claim, "accept"))
        travel(hours=4)
        samia.see(claim)
    giver = world.person("هدى")
    travel(days=31)  # the pause for two missed meals is over
    claim = samia.claim(giver.share(quantity=1, pickup_end=in_minutes(60)))
    assert giver.see(claim)["counterparty"]["no_shows_90d"] == 2
    assert samia.see(claim)["counterparty"]["no_shows_90d"] is None
    ok(giver.act(claim, "accept"))
    assert giver.see(claim)["counterparty"]["no_shows_90d"] is None, "decided: not needed any more"


def test_the_number_of_reads_does_not_grow_with_the_page(world: World) -> None:
    from sqlalchemy import event

    owner = world.person("أحمد")
    shops = [owner.open_shop(name=f"فرن {n}") for n in range(6)]
    listings = [owner.sell(shop["id"]) for shop in shops]
    for listing in listings:
        for _ in range(3):
            world.person().claim(listing)
    counts: list[int] = []

    def one(*_: Any) -> None:
        counts[-1] += 1

    event.listen(engine, "after_cursor_execute", one)
    try:
        for path, params in (
            ("/listings", {**HERE, "limit": 1}),
            ("/listings", {**HERE, "limit": 6}),
            ("/claims", {"role": "giver", "limit": 2}),
            ("/claims", {"role": "giver", "limit": 18}),
        ):
            counts.append(0)
            owner.get(path, **params)
    finally:
        event.remove(engine, "after_cursor_execute", one)
    assert counts[0] == counts[1], counts
    assert counts[2] == counts[3], counts
