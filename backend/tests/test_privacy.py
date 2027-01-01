"""What somebody took is nobody's business (contract 14.1, items 30 and 35).

Two worlds are built that differ in one thing only: whether Samia took all that food, or
Reem did. Then everybody else asks the API everything it knows how to answer. If a single
answer differs between the worlds, it says something about what Samia takes.

The list of questions comes from the API itself. A new route makes these tests fail until
somebody says here how it is called.
"""

from __future__ import annotations

import itertools
import re
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from app.core import clock
from app.core.config import settings
from app.main import app
from tests import world as people
from tests.conftest import requires_db
from tests.world import Person, World, event, number_now, offer, ok, sakbeh

NOBODY = "00000000-0000-7000-8000-000000000000"
HERE = {"lat": 33.5138, "lng": 36.2765}

_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
# Different every time by design: keys, codes and cursors (which hold an id).
_RANDOM = {
    "access_token",
    "code",
    "dev_code",
    "live_key",
    "next_cursor",
    "pickup_code",
    "qr_token",
    "record_no",
    "refresh_token",
    "tiles",
    "w240",
    "w640",
    "w1280",
}


# --- The world ----------------------------------------------------------------
@dataclass
class Scene:
    world: World
    samia: Person
    reem: Person
    givers: list[Person]
    viewers: dict[str, Person | None] = field(default_factory=dict)
    ids: dict[str, dict[str, str]] = field(
        default_factory=lambda: {
            "user_id": {},
            "provider_id": {},
            "listing_id": {},
            "claim_id": {},
            "conversation_id": {},
        }
    )

    def keep(self, kind: str, name: str, made: dict[str, Any]) -> dict[str, Any]:
        self.ids[kind][name] = made["id"]
        return made

    def names(self) -> dict[str, str]:
        return {i: f"<{name}>" for kind in self.ids.values() for name, i in kind.items()}


def _scene(world: World, *, samia_takes: bool, later: Callable[..., None]) -> Scene:
    people._numbers = itertools.count(1)
    samia, reem = world.person("سامية"), world.person("ريم")
    givers = [world.person(name) for name in ("هدى", "مها", "نور", "سلمى")]
    baker, stranger = world.person("أحمد"), world.person("غريب")
    neighbour = world.person("جار")
    scene = Scene(world, samia, reem, givers)
    scene.viewers = {
        "nobody": None,
        "stranger": stranger,
        "neighbour": neighbour,
    }
    for person in (samia, reem, *givers, baker, stranger, neighbour):
        scene.ids["user_id"][person.first_name] = str(person.id)

    # The one difference: who took all this.
    taker = samia if samia_takes else reem
    missed = scene.keep("listing_id", "missed meal", givers[0].share(lat=33.52, title="رز"))
    claim = scene.keep("claim_id", "missed meal", taker.claim(missed))
    ok(givers[0].act(claim, "accept"))
    later(hours=4)  # and never came
    givers[0].see(claim)

    # Both of them give, in exactly the same way.
    for place, person in enumerate((samia, reem)):
        first = person.share(lat=33.505 + place / 100, title="شوربة عدس")
        scene.keep("listing_id", f"first of {person.first_name}", first)
        scene.keep("provider_id", f"home of {person.first_name}", first["provider"])
        scene.keep(
            "claim_id", f"given by {person.first_name}", world.deal(person, first, givers[0])
        )
        second = person.share(lat=33.48 + place / 100, title="برغل", quantity=3)
        scene.keep("listing_id", f"second of {person.first_name}", second)
    shop = scene.keep("provider_id", "bakery", baker.open_shop())
    bread = scene.keep("listing_id", "bread", baker.sell(shop["id"]))

    # Two whose first offer nobody has taken yet; one of them has bought something.
    widad, rana = world.person("وداد"), world.person("رنا")
    for place, person in enumerate((widad, rana)):
        scene.ids["user_id"][person.first_name] = str(person.id)
        meal = person.share(lat=33.58 + place / 100, title="فتوش")
        scene.keep("listing_id", f"only one of {person.first_name}", meal)
        scene.keep("provider_id", f"home of {person.first_name}", meal["provider"])
    # In another shop: two offers at one door stand in a random order in every list.
    pastry = scene.keep("provider_id", "pastry shop", baker.open_shop(name="حلويات", lat=33.6))
    cake = scene.keep("listing_id", "cake", baker.sell(pastry["id"]))
    eater = widad if samia_takes else rana
    scene.keep("claim_id", "cake", world.deal(baker, cake, eater))

    # The neighbour eats at Samia's and writes to her.
    asked = neighbour.claim({"id": scene.ids["listing_id"]["second of سامية"]})
    ok(samia.act(asked, "accept"))
    scene.keep("claim_id", "neighbour", asked)
    talk = ok(neighbour.post("/conversations", {"claim_id": asked["id"]}), 201)
    scene.keep("conversation_id", "neighbour", talk)

    # The rest of the difference.
    for number, giver in enumerate(givers):
        meal = giver.share(lat=33.53 + number / 100, title=f"طبخة {number}")
        scene.keep("listing_id", f"meal {number}", meal)
        scene.keep("provider_id", f"giver {number}", meal["provider"])
        claim = scene.keep("claim_id", f"meal {number}", taker.claim(meal))
        if number == 3:
            break  # the last one still waits for an answer
        ok(giver.act(claim, "accept"))
        if number == 1:
            ok(giver.finish(claim, "live_type", number=number_now(claim)))
            report = ok(giver.act(claim, "report", {"kind": "behaviour"}), 201)
            path = f"/admin/reports/{report['id']}"
            ok(world.admin().request("PATCH", path, json={"status": "resolved"}))
        else:
            ok(giver.finish(claim, "attest"))
            ok(taker.act(claim, "confirm", {"agree": True}))
    scene.keep("claim_id", "bought", world.deal(baker, bread, taker, quantity=4))

    # And a company is bringing something to one of them (section 31), from a shop of its own again.
    mill = scene.keep("provider_id", "mill", baker.open_shop(name="مطحنة", lat=33.61))
    company = {"name_ar": "شركة التجربة", "name_en": "Example Shipping", "days": 2}
    company |= {"governorates": ["SY-DI", "SY-RD", "SY-HL"], "collects": True}
    carrier = ok(world.admin().post("/admin/carriers", company), 201)["id"]
    flour = scene.keep("listing_id", "flour", baker.sell(mill["id"], carriers=[carrier]))
    to = {"carrier_id": carrier, "governorate": "SY-HL", "town": "حلب", "office": True}
    to |= {"name": f"{taker.first_name} بالشحن", "phone": "0955111222"}
    parcel = ok(taker.post("/claims", {"listing_id": flour["id"], "shipping": to}), 201)
    scene.keep("claim_id", "parcel", parcel)
    ok(baker.act(parcel, "sent"))
    ok(taker.post("/conversations", {"claim_id": scene.ids["claim_id"]["bought"]}), 201)
    return scene


@pytest.fixture
def build(client, monkeypatch) -> Iterator[Callable[[bool], Scene]]:
    """Worlds that run on the same clock: it moves by a second with every request."""
    from sqlalchemy import text

    from app.db.session import engine
    from app.models import Base
    from app.services import map as offers_map
    from app.services import teasers

    monkeypatch.setattr(settings, "free_cooldown_hours", 0)
    monkeypatch.setattr(settings, "shipping", True)
    numbers = people._numbers
    now = [datetime(2027, 1, 4, 9, 0, tzinfo=UTC)]
    monkeypatch.setattr(clock, "utcnow", lambda: now[0])

    def later(**amount: float) -> None:
        now[0] += timedelta(**amount)

    send = client.request

    def request(*args: Any, **kwargs: Any) -> Any:
        later(seconds=1)
        return send(*args, **kwargs)

    monkeypatch.setattr(client, "request", request)

    def make(samia_takes: bool) -> Scene:
        now[0] = datetime(2027, 1, 4, 9, 0, tzinfo=UTC)
        offers_map.cache.clear()
        teasers.forget()
        names = ", ".join(table.name for table in Base.metadata.sorted_tables)
        with engine.begin() as connection:
            connection.execute(text("SET LOCAL session_replication_role = replica"))
            connection.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))
        return _scene(World(client), samia_takes=samia_takes, later=later)

    yield make
    people._numbers = numbers


# --- The questions ------------------------------------------------------------
_WHY = {"reason": "بدون سبب"}
# How to ask, where a question needs more than its path. A function gets the scene.
QUERIES: dict[str, list[dict[str, Any]]] = {
    "GET /geo/coverage": [HERE],
    "GET /geo/address": [HERE],
    "GET /geo/search": [{"q": "فرن", **HERE}, {"q": "الشام"}],
    "GET /shops": [{"bbox": "36.23,33.47,36.32,33.56"}, {"bbox": "36.23,33.55,36.32,33.65"}],
    "GET /shops/on-street": [{"street": "شارع بغداد", **HERE}],
    "GET /map": [
        {"bbox": "36.0,33.3,36.6,33.8", "zoom": 14},
        {"bbox": "36.0,33.3,36.6,33.8", "zoom": 14, "verified": True},
        {"bbox": "32,30,43,38", "zoom": 6},
    ],
    "GET /listings": [
        HERE,
        {**HERE, "sort": "newest"},
        {**HERE, "sort": "discount"},
        {**HERE, "q": "سامية"},
        {**HERE, "verified": True},
        {"governorate": "SY-DI", "offer_type": "free"},
        {"provider_id": "<home of سامية>"},
        {"ids": "<first of سامية>,<second of سامية>,<meal 1>"},
    ],
    "GET /public/offers": [{}, {"offer_type": "free", "limit": 24}, {"governorate": "SY-DI"}],
    "GET /claims": [{}, {"role": "giver"}, {"role": "giver", "provider_id": "<home of سامية>"}],
    "GET /invoices": [{}, {"side": "seller"}],
    "GET /admin/invoices": [{}, {"q": "سامية"}],
    "GET /paid": [{}, {"side": "shop"}, {"side": "shop", "provider_id": "<home of سامية>"}],
    "GET /listings/mine": [{}, {"state": "past"}, {"provider_id": "<home of سامية>"}],
    "GET /admin/search": [{"q": "سامية"}],
    "GET /admin/insights": [{"from": "2027-01-01", "to": "2027-01-31"}],
    "GET /admin/insights/export": [{"from": "2027-01-01", "to": "2027-01-31", "group": "category"}],
}
BODIES: dict[str, Callable[[Scene], list[Any]]] = {
    "POST /auth/signup": lambda s: [
        {
            "first_name": "جديد",
            "last_name": "جديد",
            "phone": phone,
            "password": "demo12345",
            "channel": "email",
            "email": f"new{phone[-3:]}@example.com",
        }
        for phone in (s.samia.phone, "+963955000001")
    ],
    "POST /auth/resend": lambda s: [{"user_id": str(s.samia.id)}],
    "POST /auth/verify": lambda s: [{"user_id": str(s.samia.id), "code": "000000"}],
    "POST /auth/login": lambda s: [{"identifier": s.samia.phone, "password": "wrong-password"}],
    "POST /auth/google": lambda s: [{"credential": "a.b.c"}],
    "POST /auth/email/start": lambda s: [{"email": s.samia.email}, {"email": "x@example.com"}],
    "POST /auth/email/verify": lambda s: [{"email": s.samia.email, "code": "000000"}],
    "POST /auth/refresh": lambda s: [{"refresh_token": "x" * 40}],
    "POST /auth/logout": lambda s: [{"refresh_token": "x" * 40}],
    "POST /auth/password/forgot": lambda s: [{"identifier": s.samia.phone}],
    "POST /auth/password/reset": lambda s: [
        {"identifier": s.samia.phone, "code": "000000", "new_password": "demo12345"}
    ],
    "DELETE /users/me": lambda s: [{"password": "demo12345"}],
    "PATCH /users/me": lambda s: [{"alias": "سامية"}, {"locale": "en"}],
    "PUT /users/me/device": lambda s: [{"platform": "ios", "token": "t"}],
    "POST /users/me/notices/read": lambda s: [{"up_to_id": NOBODY}],
    "PATCH /users/me/alerts": lambda s: [{"on": False}, {"km": 5, "point": HERE}],
    "POST /blocks": lambda s: [
        {"claim_id": i} for name, i in s.ids["claim_id"].items() if name != "neighbour"
    ],
    "POST /providers": lambda s: [{"name": "دكان", "kind": "grocery", **HERE}],
    "PATCH /providers/{provider_id}": lambda s: [{"name": "غيره"}],
    "POST /providers/{provider_id}/members": lambda s: [{"email": s.samia.email}],
    "POST /media": lambda s: [None],
    "POST /listings/draft": lambda s: [None],
    "POST /ask": lambda s: [{"text": "بدي خبز"}],
    "POST /listings": lambda s: [
        sakbeh(),
        offer(s.ids["provider_id"]["bakery"]),
        offer(s.ids["provider_id"]["home of سامية"]),
    ],
    "PATCH /listings/{listing_id}": lambda s: [{"title": "غيره"}, {"status": "paused"}],
    "PUT /listings/{listing_id}/stock": lambda s: [{"quantity_available": 1}],
    "POST /paid": lambda s: [
        *({"listing_id": i, "quantity": 1} for i in s.ids["listing_id"].values()),
        *(
            {"provider_id": i, "title": "لبن", "category": "dairy_eggs", "quantity": 2}
            for i in s.ids["provider_id"].values()
        ),
    ],
    "POST /paid/{paid_id}/price": lambda s: [{"amount": "100"}],
    "POST /paid/{paid_id}/sent": lambda s: [{"way": "hand"}],
    "POST /paid/{paid_id}/received": lambda s: [{}],
    "POST /paid/{paid_id}/again": lambda s: [{}],
    "POST /complaints": lambda s: [{"kind": "idea", "note": "فكرة صغيرة"}],
    "POST /listings/{listing_id}/report": lambda s: [{"kind": "other"}],
    "POST /claims": lambda s: [{"listing_id": i} for i in s.ids["listing_id"].values()],
    "POST /claims/{claim_id}/cancel": lambda s: [None],
    "PUT /claims/{claim_id}/shipping": lambda s: [
        {
            "carrier_id": NOBODY,
            "governorate": "SY-DI",
            "town": "دمشق",
            "name": "غريب",
            "phone": "0944555666",
            "address": {"street": "شارع بغداد"},
        }
    ],
    "POST /claims/{claim_id}/sent": lambda s: [{}, {"ref": "A-1"}],
    "POST /claims/{claim_id}/share-phone": lambda s: [{"on": True}],
    "POST /claims/{claim_id}/giver-absent": lambda s: [None],
    "POST /claims/{claim_id}/presence": lambda s: [{}],
    "POST /claims/{claim_id}/handover": lambda s: [
        event("attest", client_event_id=NOBODY),
        event("live_type", client_event_id=NOBODY, number="1234"),
    ],
    "POST /claims/{claim_id}/confirm": lambda s: [{"agree": True}],
    "POST /claims/{claim_id}/report": lambda s: [{"kind": "other"}],
    "POST /handovers/sync": lambda s: [
        {
            "events": [
                {**event("attest", client_event_id=str(uuid.UUID(int=n))), "claim_id": i}
                for n, i in enumerate(s.ids["claim_id"].values())
            ]
        }
    ],
    "POST /keeper/{link}/handover": lambda s: [
        {"client_event_id": NOBODY, "claim_id": i, "number": "1234"}
        for i in s.ids["claim_id"].values()
    ],
    "POST /conversations": lambda s: [
        *({"claim_id": i} for i in s.ids["claim_id"].values()),
        *({"listing_id": i} for i in s.ids["listing_id"].values()),
    ],
    "POST /conversations/{conversation_id}/messages": lambda s: [
        {"client_id": NOBODY, "content": "مرحبا"}
    ],
    "POST /verifications": lambda s: [
        {},
        {"provider_id": s.ids["provider_id"]["home of سامية"]},
        {"provider_id": s.ids["provider_id"]["bakery"]},
    ],
    "POST /admin/carriers": lambda s: [
        {"name_ar": "شركة", "name_en": "Company", "governorates": ["SY-DI"], "days": 2}
    ],
    "PATCH /admin/carriers/{carrier_id}": lambda s: [{"is_on": False}],
    "POST /admin/products": lambda s: [{"name_ar": "خبز", "name_en": "Bread", "category": "bread"}],
    "PATCH /admin/products/{product_id}": lambda s: [{"name_ar": "خبز"}],
    "POST /admin/product-names/{name_id}/link": lambda s: [{"product_id": NOBODY}],
    "POST /admin/verifications/{verification_id}/decide": lambda s: [{"approve": True}],
    "POST /admin/providers/{provider_id}/unverify": lambda s: [_WHY],
    "POST /admin/users/{user_id}/unverify": lambda s: [_WHY],
    "PATCH /admin/reports/{report_id}": lambda s: [{"status": "open"}],
    "POST /admin/listings/{listing_id}/notify-takers": lambda s: [{"kind": "food_clear"}],
    "POST /admin/listings/{listing_id}/{action}": lambda s: [_WHY],
    "POST /admin/providers/{provider_id}/suspend": lambda s: [{"on": True, **_WHY}],
    "POST /admin/users/{user_id}/suspend": lambda s: [{"on": True, **_WHY}],
}
# Path parameters of things that only administrators or the person themselves can name.
_UNKNOWN = {
    "block_id",
    "paid_id",
    "invoice_id",
    "report_id",
    "verification_id",
    "product_id",
    "name_id",
    "carrier_id",
}
# The link the giver sent to whoever keeps it is a secret, in nobody's answer but the giver's.
# So all others can only guess (test_keeper.py guesses with the right offer as well).
_FIXED = {"action": ["hide"], "job_id": ["1"], "link": [f"{NOBODY}.{'x' * 24}"]}
# The code printed on an invoice is known to whoever holds it, and to nobody else.
_FIXED["code"] = ["A" * 16]
# Afterwards there is nobody left to ask as.
_LAST = ("POST /auth/logout", "DELETE /users/me")


def _operations() -> list[tuple[str, dict[str, Any]]]:
    found = [
        (f"{method.upper()} {path.removeprefix('/api/v1')}", operation)
        for path, methods in app.openapi()["paths"].items()
        for method, operation in methods.items()
    ]
    # Reading first, so that nothing asked changes an answer.
    return sorted(found, key=lambda one: (one[0] in _LAST, not one[0].startswith("GET ")))


def _paths(template: str, scene: Scene) -> list[tuple[str, str]]:
    """Every path a template stands for, with a name that is the same in both worlds."""
    names = re.findall(r"\{(\w+)\}", template)
    choices: list[list[tuple[str, str]]] = []
    for name in names:
        if name in scene.ids:
            choices.append(list(scene.ids[name].items()))
        elif name in _FIXED:
            choices.append([(value, value) for value in _FIXED[name]])
        else:
            assert name in _UNKNOWN, f"say in test_privacy.py what {{{name}}} may be"
            choices.append([("unknown", NOBODY)])
    result = []
    for combination in itertools.product(*choices):
        path, label = template, template
        for name, (known_as, value) in zip(names, combination, strict=True):
            path = path.replace(f"{{{name}}}", value)
            label = label.replace(f"{{{name}}}", f"<{known_as}>")
        result.append((label, path))
    return result


def _questions(scene: Scene) -> Iterator[tuple[str, str, str, dict[str, Any], Any]]:
    by_name = {name: i for i, name in scene.names().items()}

    def fill(value: Any) -> Any:
        if isinstance(value, str):
            return re.sub(r"<[^>]+>", lambda found: by_name[found[0]], value)
        return value

    for name, operation in _operations():
        method, template = name.split(" ", 1)
        needed = [p["name"] for p in operation.get("parameters", []) if p.get("required")]
        needed = [p for p in needed if f"{{{p}}}" not in template and p != "Idempotency-Key"]
        assert not needed or name in QUERIES, f"say in test_privacy.py how to ask {name}"
        if "requestBody" in operation:
            assert name in BODIES, f"say in test_privacy.py what to send to {name}"
        for label, path in _paths(template, scene):
            for query in QUERIES.get(name, [{}]):
                filled = {key: fill(value) for key, value in query.items()}
                for body in BODIES[name](scene) if name in BODIES else [None]:
                    yield f"{method} {label} {query or ''}", method, path, filled, body


def _normal(value: Any, names: dict[str, str], key: str = "") -> Any:
    if key in _RANDOM and value is not None:
        return "*"
    if isinstance(value, dict):
        return {k: _normal(v, names, k) for k, v in value.items()}
    if isinstance(value, list):
        return [_normal(v, names) for v in value]
    if isinstance(value, str):
        return _UUID.sub(lambda found: names.get(found[0], "<id>"), value)
    return value


def _ask_everything(scene: Scene) -> list[tuple[str, int, Any]]:
    names = scene.names()
    answers = []
    for who, viewer in scene.viewers.items():
        for label, method, path, query, body in _questions(scene):
            headers = {"Idempotency-Key": str(uuid.uuid4())}
            more: dict[str, Any] = {"params": query, "headers": headers}
            if path in ("/media", "/listings/draft"):
                more["files"] = {"file": ("a.txt", b"no picture", "text/plain")}
            elif body is not None:
                more["json"] = body
            prefix = "" if path.startswith("/health") else "/api/v1"
            if viewer is None or prefix == "":
                answer = scene.world.client.request(method, f"{prefix}{path}", **more)
            else:
                answer = viewer.request(method, path, **more)
            content = answer.headers.get("content-type", "")
            said = answer.json() if answer.content and "json" in content else answer.text
            answers.append((f"{who}: {label}", answer.status_code, _normal(said, names)))
    return answers


def _where(one: Any, other: Any, path: str = "") -> str:
    """The first place where two answers differ."""
    if isinstance(one, dict) and isinstance(other, dict) and one.keys() == other.keys():
        return next(_where(one[k], other[k], f"{path}.{k}") for k in one if one[k] != other[k])
    if isinstance(one, list | tuple) and isinstance(other, list | tuple) and len(one) == len(other):
        both = enumerate(zip(one, other, strict=True))
        return next(_where(a, b, f"{path}[{n}]") for n, (a, b) in both if a != b)
    return f"{path}: {one!r} != {other!r}"


# --- Item 30 ------------------------------------------------------------------
@requires_db
def test_nobody_else_can_tell_who_took_the_food(build) -> None:
    scene = build(True)
    samia_took = _ask_everything(scene)
    reem_took = _ask_everything(build(False))
    assert len(samia_took) == len(reem_took) > 900
    pairs = zip(samia_took, reem_took, strict=True)
    different = [(one[0], _where(one, other)) for one, other in pairs if one != other]
    assert not different, different[:5]
    # The questions were real ones: strangers did get to see the two of them.
    seen = [said for label, status, said in samia_took if "<home of سامية>" in label]
    assert any(isinstance(s, dict) and s.get("trust", {}).get("deals") == 1 for s in seen)


@requires_db
def test_the_comparison_notices_what_the_giver_may_see(build) -> None:
    """The control: the giver who is being asked does see a difference, and only in what
    contract 14.1 allows them."""
    shown = []
    for samia_takes in (True, False):
        scene = build(samia_takes)
        giver = scene.givers[3]
        meal = {"id": scene.ids["listing_id"]["second of سامية"]}
        claim = giver.see({"id": scene.ids["claim_id"]["meal 3"]})
        shown.append(claim["counterparty"])
        # And back again: a taker sees what the giver gave, whatever the giver took.
        asked = giver.claim(meal)
        shown.append(giver.see(asked)["counterparty"])
    assert shown[0] == shown[2] | {"first_name": "سامية"}, "Samia and Reem live the same life"
    assert (shown[0]["trust"]["deals"], shown[0]["trust"]["people"]) == (5, 4)
    assert shown[0]["no_shows_90d"] == 1
    assert shown[1] == shown[3]
    assert shown[1]["trust"]["deals"] == 1 and shown[1]["no_shows_90d"] is None


@requires_db
def test_not_even_the_giver_learns_how_many_meals_were_free(world: World, monkeypatch) -> None:
    monkeypatch.setattr(settings, "free_cooldown_hours", 0)
    seen = []
    for free in (4, 0):
        samia, baker = world.person("سامية"), world.person("أحمد")
        shop = baker.open_shop()
        for number in range(4):
            if number < free:
                terms = {"offer_type": "free", "price": None, "original_price": None}
                listing = baker.sell(shop["id"], **terms)
            else:
                listing = baker.sell(shop["id"])
            world.deal(baker, listing, samia)
        giver = world.person("هدى")
        claim = samia.claim(giver.share())
        seen.append(giver.see(claim)["counterparty"])
        seen[-1]["trust"].pop("since")
    assert seen[0] == seen[1]
    assert seen[0]["trust"]["deals"] == 4


# --- What the answers are made of ---------------------------------------------
def _fields(schema: Any, every: dict[str, Any], seen: frozenset[str] = frozenset()) -> set[str]:
    """Every field name in a schema, with the schemas inside it."""
    found: set[str] = set()
    if isinstance(schema, list):
        for part in schema:
            found |= _fields(part, every, seen)
    elif isinstance(schema, dict):
        if ref := schema.get("$ref"):
            name = ref.rsplit("/", 1)[-1]
            return _fields(every[name], every, seen | {name}) if name not in seen else set()
        found |= set(schema.get("properties", {}))
        for key, part in schema.items():
            if key == "properties":
                for inner in part.values():
                    found |= _fields(inner, every, seen)
            else:
                found |= _fields(part, every, seen)
    return found


def test_no_shape_has_a_place_for_it() -> None:
    """Fields about somebody's record, and the only answers that have them."""
    spec = app.openapi()
    about_people = {"no_shows_90d", "no_shows_30d", "completed_pickups", "free_paused_until"}
    where: dict[str, set[str]] = {}
    for name, operation in _operations():
        for status, answer in operation["responses"].items():
            for content in answer.get("content", {}).values():
                fields = _fields(content.get("schema"), spec["components"]["schemas"])
                if status.startswith("2"):
                    for one in fields:
                        where.setdefault(one, set()).add(name)
    mine = {"GET /users/me", "PATCH /users/me", "POST /auth/verify", "POST /auth/login"}
    mine |= {"POST /auth/refresh", "POST /auth/google", "POST /auth/email/verify"}
    claims = set(where["counterparty"])
    assert all("/claims" in name or "/handovers" in name for name in claims)
    assert where["no_shows_90d"] == claims
    assert where["completed_pickups"] == mine | {"GET /admin/users/{user_id}"}
    assert where["free_paused_until"] == mine
    assert where["no_shows_30d"] == {"GET /admin/users/{user_id}"}
    counts = {one for one in where if "free" in one} - about_people
    # Of offers (maps, insights), of a rule (config), of one claim. Never of a person.
    assert counts == {
        "free",
        "free_count",
        "free_offers",
        "free_hold_minutes_default",
        "is_free",
    }
    assert where["free"] == {"GET /public/map"}
