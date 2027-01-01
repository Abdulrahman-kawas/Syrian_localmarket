"""Invoices, and who took which one out (contract, section 27)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest

from app.core.config import settings
from app.db.session import SessionLocal
from app.invoice import sheet, words
from app.models import Invoice, InvoicePull, Provider
from app.services import invoices
from tests.conftest import requires_db
from tests.world import Person, World, event, number_now, ok, refused

BILLING = {"legal_name": "شركة الورد", "register_no": "45871", "tax_no": "100-233-981"}
NOW = datetime(2027, 1, 1, 21, 30, tzinfo=UTC)


# --- The sheet, without a database --------------------------------------------
@pytest.mark.parametrize(
    ("amount", "arabic", "english"),
    [
        ("1", "ليرة سورية واحدة", "One Syrian pound"),
        ("2", "ليرتان سوريتان", "Two Syrian pounds"),
        ("3", "ثلاث ليرات سورية", "Three Syrian pounds"),
        ("11", "إحدى عشرة ليرة سورية", "Eleven Syrian pounds"),
        ("21", "إحدى وعشرون ليرة سورية", "Twenty-one Syrian pounds"),
        ("100", "مئة ليرة سورية", "One hundred Syrian pounds"),
        ("200", "مئتا ليرة سورية", "Two hundred Syrian pounds"),
        ("315", "ثلاثمئة وخمس عشرة ليرة سورية", "Three hundred and fifteen Syrian pounds"),
        ("2000", "ألفا ليرة سورية", "Two thousand Syrian pounds"),
        ("3200", "ثلاثة آلاف ومئتا ليرة سورية", "Three thousand two hundred Syrian pounds"),
        ("11000", "أحد عشر ألف ليرة سورية", "Eleven thousand Syrian pounds"),
        (
            "12500",
            "اثنا عشر ألفاً وخمسمئة ليرة سورية",
            "Twelve thousand five hundred Syrian pounds",
        ),
        ("2000000", "مليونا ليرة سورية", "Two million Syrian pounds"),
        (
            "12.25",
            "اثنتا عشرة ليرة سورية وخمسة وعشرون قرشاً",
            "Twelve Syrian pounds and twenty-five piastres",
        ),
        ("0.50", "خمسون قرشاً", "Fifty piastres"),
    ],
)
def test_an_amount_in_words(amount: str, arabic: str, english: str) -> None:
    assert words.arabic(Decimal(amount)) == f"فقط {arabic} لا غير"
    assert words.english(Decimal(amount)) == f"{english} only"


def _content(**changes: Any) -> dict[str, Any]:
    line = {
        "title": "كنافة 🍰 Kunafa",
        "quantity": 3,
        "unit": "كيلو",
        "unit_price": "420.00",
        "list_price": "700.00",
        "amount": "1260.00",
    }
    return {
        "seller": {
            "name": "حلويات الورد",
            "shop": True,
            "address_note": "شارع الياسمين، بناء 24",
            "area": {"ar": "الإنشاءات، حمص", "en": "Al-Inshaat, Homs"},
            "phone": "+963944111222",
            "register_no": "45871",
            "tax_no": None,
        },
        "buyer": {"name": "هدى", "tax_no": None},
        "lines": [line],
        "delivery_fee": "25.00",
        "record_no": "DI-NTW6-297",
        "at": NOW.isoformat(),
        "way": "delivery",
        "pay": "cash",
        "pay_ref": None,
        **changes,
    }


def _paper(**changes: Any) -> sheet.Paper:
    values: dict[str, Any] = {
        "document": "invoice",
        "number": "000012",
        "code": "A7K2M9QXW4PTB6RH",
        "link": "https://example.com/offers.html#receipt=A7K2M9QXW4PTB6RH",
        "total": Decimal("1285"),
        "issued_at": NOW,
        "voided_at": None,
        "void_reason": None,
        **changes,
    }
    return sheet.Paper(**values)


@pytest.mark.parametrize("lang", ["ar", "en"])
def test_every_kind_of_sheet_is_one_page(lang: str) -> None:
    """Whatever is on it: words for every way, every payment and every reason are there, and
    nothing a person typed is too long or too strange for it."""
    wild = "اسم طويل جداً " * 30 + "🍞 Ж \u2029"
    home = {"name": "Ж", "shop": False, "address_note": None, "phone": None}
    home |= {"area": {"ar": "حلب", "en": "Aleppo"}, "register_no": None, "tax_no": None}
    many = [
        (_content(way=way, pay=pay, pay_ref="TX 991"), _paper())
        for way in ("pickup", "delivery", "third", "for_others")
        for pay in ("cash", "hand", "sham_cash", "bank", "other", "received")
    ]
    many += [
        (_content(), _paper(voided_at=NOW, void_reason=reason))
        for reason in ("disputed", "returned")
    ]
    many.append((_content(seller=home, record_no=None), _paper(document="receipt")))
    strange = _content(buyer={"name": wild, "tax_no": wild}, pay_ref=wild)
    strange["lines"][0] |= {"title": wild, "unit": wild, "quantity": 60_000}
    strange["seller"] |= {"name": wild, "address_note": wild, "tax_no": wild}
    many.append((strange, _paper(total=Decimal("999999999999.99"))))
    for content, paper in many:
        pdf = sheet.draw(content, paper, lang)
        assert pdf.startswith(b"%PDF-") and b"/Count 1" in pdf


def test_the_day_on_the_sheet_is_the_one_in_syria() -> None:
    late = sheet._Sheet("ar")
    assert late.day(NOW) == "2 كانون الثاني 2027", "half past midnight in Damascus"
    assert sheet._Sheet("en").day(NOW, hour=True) == "2 January 2027, 00:30"


# --- Who gets one ---------------------------------------------------------------
@pytest.fixture
def scene(world: World, monkeypatch) -> tuple[Person, Person, str]:
    """Somebody who buys, a baker, and the baker's shop."""
    monkeypatch.setattr(settings, "free_cooldown_hours", 0)
    buyer, baker = world.person("هدى"), world.person("أحمد")
    shop = baker.open_shop(address_note="شارع بغداد، جنب الفرن", phone="011 222 3333")["id"]
    saved = ok(baker.request("PATCH", f"/providers/{shop}", json={"billing": BILLING}))
    assert saved["billing"] == BILLING
    return buyer, baker, shop


def _only(person: Person, **query: Any) -> dict[str, Any]:
    (one,) = person.get("/invoices", **query)["items"]
    found: dict[str, Any] = one
    return found


def _written(invoice: dict[str, Any]) -> dict[str, Any]:
    with SessionLocal() as db:
        return db.get_one(Invoice, invoice["id"]).content


@requires_db
def test_a_paid_handover_writes_one(world: World, scene) -> None:
    buyer, baker, shop = scene
    bread = baker.sell(shop, unit_label="ربطة")
    claim = buyer.claim(bread, 3)
    assert buyer.see(claim)["invoice"] is None, "nothing has changed hands"
    ok(baker.finish(claim, "live_type", number=number_now(claim)))

    mine, theirs = _only(buyer), _only(baker, side="seller")
    assert mine["id"] == theirs["id"] and mine["code"] == theirs["code"]
    assert (mine["side"], theirs["side"]) == ("buyer", "seller")
    assert (mine["document"], mine["number"], mine["total"]) == ("invoice", "000001", "150.00")
    assert (mine["title"], mine["quantity"], mine["unit_label"]) == ("خبز عربي", 3, "ربطة")
    assert mine["seller"] == {"id": shop, "kind": "bakery", "name": "شركة الورد"}
    assert (mine["buyer_name"], mine["source"], mine["claim_id"]) == (
        "هدى",
        "handover",
        claim["id"],
    )
    assert (mine["voided_at"], mine["pulls_count"], mine["pulls"]) == (None, 0, [])
    for person in (buyer, baker):
        assert person.see(claim)["invoice"] == {
            "id": mine["id"],
            "number": "000001",
            "document": "invoice",
            "voided": False,
        }
    content = _written(mine)
    assert content["lines"][0]["unit_price"] == "50.00"
    assert content["lines"][0]["list_price"] == "100.00"
    assert content["record_no"] == claim["record_no"] and content["way"] == "pickup"
    assert content["seller"]["address_note"] == "شارع بغداد، جنب الفرن"
    assert content["seller"]["phone"] == "+963112223333"
    assert buyer.phone not in str(content) and "تجربة" not in str(content), "no full name"


@requires_db
def test_a_handover_that_arrives_late_and_twice_writes_one(world: World, scene) -> None:
    buyer, baker, shop = scene
    claim = buyer.claim(baker.sell(shop), 2)
    written = {**event("live_type", number=number_now(claim)), "claim_id": claim["id"]}
    for _ in range(2):
        (answer,) = ok(baker.post("/handovers/sync", {"events": [written]}))
        assert (answer["result"], answer["claim"]["invoice"]["number"]) == ("completed", "000001")
    assert _only(buyer)["total"] == "100.00"


@requires_db
def test_a_gift_has_none(world: World, scene) -> None:
    buyer, baker, _ = scene
    world.deal(baker, baker.share(), buyer)
    assert buyer.get("/invoices")["items"] == []
    assert baker.get("/invoices", side="seller")["items"] == []


@requires_db
def test_a_home_writes_a_receipt_that_does_not_say_where_it_is(world: World) -> None:
    giver, taker = world.person("أبو سامر"), world.person("سامر")
    food = giver.share(offer_type="sale", price="20.00", original_price="40.00")
    world.deal(giver, food, taker)
    receipt = _only(taker)
    assert (receipt["document"], receipt["seller"]["name"]) == ("receipt", "أبو سامر")
    content = _written(receipt)
    assert content["seller"]["address_note"] is None and content["seller"]["phone"] is None
    for secret in ("الياسمين", "طابق", giver.phone, "تجربة"):
        assert secret not in str(content)


@requires_db
def test_delivery_is_a_line_of_its_own(world: World, scene) -> None:
    buyer, baker, shop = scene
    fee = {"fee": "25.00", "radius_km": 10}
    bread = baker.sell(shop, delivery=fee)
    to = {
        "address": {"street": "شارع النور"},
        "phone": "0944111222",
        "lat": 33.5138,
        "lng": 36.2765,
    }
    body = {"listing_id": bread["id"], "quantity": 2, "delivery": to}
    claim = ok(buyer.post("/claims", body), 201)
    if claim["state"] == "awaiting_giver":
        ok(baker.act(claim, "accept"))
    ok(baker.finish(claim, "live_type", number=number_now(claim)))
    invoice = _only(buyer)
    content = _written(invoice)
    assert invoice["total"] == "125.00"
    assert (content["lines"][0]["amount"], content["delivery_fee"]) == ("100.00", "25.00")
    assert content["way"] == "delivery"
    assert "شارع النور" not in str(content), "where the buyer lives is not printed"


@requires_db
def test_the_name_somebody_wants_on_it(world: World, scene) -> None:
    buyer, baker, shop = scene
    firm = {"name": "مطعم النخيل", "tax_no": "77-12"}
    saved = ok(buyer.request("PATCH", "/users/me", json={"bill_to": firm}))
    assert saved["bill_to"] == firm
    world.deal(baker, baker.sell(shop), buyer)
    assert _written(_only(buyer))["buyer"] == firm
    assert ok(buyer.request("PATCH", "/users/me", json={"bill_to": None}))["bill_to"] is None
    assert _written(_only(buyer))["buyer"] == firm, "an old sheet does not change"


@requires_db
def test_every_seller_counts_alone_and_without_a_gap(world: World, scene) -> None:
    buyer, baker, shop = scene
    other = world.person("نور")
    hers = other.open_shop(name="بقالة نور", kind="grocery")["id"]
    # Two offers, so that the lock of one offer does not line them all up.
    offers = [baker.sell(shop), baker.sell(shop)]
    claims = [world.person(f"زبون {n}").claim(offers[n % 2]) for n in range(6)]

    def finish(claim: dict[str, Any]) -> Any:
        return baker.finish(claim, "live_type", number=number_now(claim))

    with ThreadPoolExecutor(6) as pool:
        for answer in pool.map(finish, claims):
            ok(answer)
    world.deal(other, other.sell(hers), buyer)
    numbers = [one["number"] for one in baker.get("/invoices", side="seller")["items"]]
    assert sorted(numbers) == [f"{n:06}" for n in range(1, 7)]
    assert _only(other, side="seller")["number"] == "000001"
    with SessionLocal() as db:
        assert db.get_one(Provider, shop).invoice_seq == 6


@requires_db
def test_paid_for_somebody_else(world: World, scene) -> None:
    payer, baker, shop = scene
    world.approve(baker, shop)
    bread = baker.sell(shop)
    paid = ok(payer.post("/paid", {"listing_id": bread["id"], "quantity": 5}), 201)
    assert paid["invoice"] is None
    sent = {"way": "sham_cash", "reference": "TX 991"}
    ok(payer.post(f"/paid/{paid['id']}/sent", sent))
    done = ok(baker.post(f"/paid/{paid['id']}/received", {}))
    invoice = _only(payer)
    assert done["invoice"]["id"] == invoice["id"]
    assert payer.get("/paid")["items"][0]["invoice"]["number"] == "000001"
    assert (invoice["source"], invoice["paid_id"]) == ("paid", paid["id"])
    assert (invoice["total"], invoice["quantity"]) == ("250.00", 5)
    content = _written(invoice)
    assert (content["pay"], content["pay_ref"], content["way"]) == (
        "sham_cash",
        "TX 991",
        "for_others",
    )
    # Who takes a portion gets no invoice, and the payer's says nothing about them.
    world.deal(baker, done["gift"], world.person("سامر"))
    assert len(baker.get("/invoices", side="seller")["items"]) == 1
    # The rest of the money goes back: the sheet stays, and is not good any more.
    ok(baker.post(f"/paid/{paid['id']}/close"))
    after = _only(payer)
    assert after["void_reason"] == "returned" and after["voided_at"]
    assert payer.get(f"/paid/{paid['id']}")["invoice"]["voided"]


@requires_db
def test_what_one_side_disputes_is_void_and_its_number_stays(world: World, scene) -> None:
    buyer, baker, shop = scene
    claim = buyer.claim(baker.sell(shop))
    ok(baker.finish(claim, "attest"))
    assert _only(buyer)["voided_at"] is None, "the buyer may want it right away"
    ok(buyer.act(claim, "confirm", {"agree": False, "note": "ما استلمت"}))
    mine = _only(buyer)
    assert (mine["void_reason"], mine["number"]) == ("disputed", "000001")
    assert buyer.see(claim)["invoice"]["voided"]
    world.deal(baker, baker.sell(shop), world.person("نور"))
    newest = baker.get("/invoices", side="seller")["items"][0]
    assert (newest["number"], newest["voided_at"]) == ("000002", None)


# --- Taking it out --------------------------------------------------------------
def _take_out(person: Person, invoice: dict[str, Any], **query: Any) -> Any:
    return person.request("POST", f"/invoices/{invoice['id']}/pdf", params=query)


@requires_db
def test_both_sides_see_who_took_it_out_and_when(world: World, scene) -> None:
    buyer, baker, shop = scene
    helper = world.person("رامي")
    ok(baker.post(f"/providers/{shop}/members", {"email": helper.email}), 201)
    world.deal(baker, baker.sell(shop), buyer)
    invoice = _only(buyer)

    pdf = _take_out(buyer, invoice)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.headers["cache-control"] == "no-store"
    assert 'filename="lamma-invoice-000001-ar.pdf"' in pdf.headers["content-disposition"]
    assert _take_out(helper, invoice, lang="en").status_code == 200
    assert _take_out(baker, invoice, lang="fr").status_code == 422

    def pulls(person: Person) -> list[tuple[str, str, str]]:
        found = person.get(f"/invoices/{invoice['id']}")
        assert found["pulls_count"] == 2 and all(one["at"] for one in found["pulls"])
        return [(one["side"], one["name"], one["lang"]) for one in found["pulls"]]

    # The shop knows which of its people it was; the buyer hears that it was the shop.
    assert pulls(baker) == [("seller", "رامي تجربة", "en"), ("buyer", "هدى", "ar")]
    assert pulls(buyer) == [("seller", "شركة الورد", "en"), ("buyer", "هدى", "ar")]
    with SessionLocal() as db:
        assert db.query(InvoicePull).filter_by(invoice_id=invoice["id"]).count() == 2


@requires_db
def test_only_the_newest_twenty_are_listed(world: World, scene) -> None:
    buyer, baker, shop = scene
    world.deal(baker, baker.sell(shop), buyer)
    invoice = _only(buyer)
    with SessionLocal() as db:
        for _ in range(23):
            invoices.pull(db, invoice["id"], buyer_row(db, buyer), "ar", "testserver")
    found = buyer.get(f"/invoices/{invoice['id']}")
    assert (found["pulls_count"], len(found["pulls"])) == (23, 20)


def buyer_row(db: Any, person: Person) -> Any:
    from app.models import User

    return db.get_one(User, person.id)


@requires_db
def test_strangers_do_not_even_learn_that_it_exists(world: World, scene) -> None:
    buyer, baker, shop = scene
    stranger = world.person("غريب")
    other_shop = stranger.open_shop(name="محل تاني")["id"]
    world.deal(baker, baker.sell(shop), buyer)
    invoice = _only(buyer)
    refused(stranger.request("GET", f"/invoices/{invoice['id']}"), "NOT_FOUND")
    refused(_take_out(stranger, invoice), "NOT_FOUND")
    refused(world.admin().request("GET", f"/invoices/{invoice['id']}"), "NOT_FOUND")
    asked = {"side": "seller", "provider_id": shop}
    refused(stranger.request("GET", "/invoices", params=asked), "FORBIDDEN")
    assert stranger.get("/invoices", side="seller", provider_id=other_shop)["items"] == []
    assert buyer.get("/invoices", side="seller")["items"] == []
    assert stranger.get(f"/providers/{shop}")["billing"] is None
    refused(world.client.get(f"/api/v1/invoices/{invoice['id']}"), "UNAUTHORIZED")


@requires_db
def test_whoever_holds_the_sheet_may_ask_whether_it_is_real(world: World, scene) -> None:
    buyer, baker, shop = scene
    claim = buyer.claim(baker.sell(shop), 2)
    ok(baker.finish(claim, "attest"))
    code = _only(buyer)["code"]
    spaced = f"{code[:4].lower()} {code[4:8]} {code[8:12]}-{code[12:]}"
    for typed in (code, spaced):
        said = ok(world.client.get(f"/api/v1/public/invoices/{typed}"))
        assert (said["number"], said["total"], said["voided_at"]) == ("000001", "100.00", None)
        assert said["seller_name"] == "شركة الورد" and "هدى" not in str(said)
    ok(buyer.act(claim, "confirm", {"agree": False}))
    assert ok(world.client.get(f"/api/v1/public/invoices/{code}"))["void_reason"] == "disputed"
    refused(world.client.get("/api/v1/public/invoices/AAAABBBBCCCCDDDD"), "NOT_FOUND")


@requires_db
def test_the_link_on_the_sheet(world: World, scene, monkeypatch) -> None:
    buyer, baker, shop = scene
    world.deal(baker, baker.sell(shop), buyer)
    invoice = _only(buyer)

    def link(host: str) -> str:
        with SessionLocal() as db:
            paper = invoices.pull(db, invoice["id"], buyer_row(db, buyer), "ar", host)[1]
            return paper.link.removesuffix(f"/offers.html#receipt={invoice['code']}")

    assert link("lamma.example.com") == "https://lamma.example.com"
    assert link("localhost:8200") == "http://localhost:8200"
    monkeypatch.setattr(settings, "site_url", "https://www.example.com/")
    assert link("api.example.com") == "https://www.example.com"


@requires_db
def test_administrators_find_one_by_what_is_on_it(world: World, scene) -> None:
    buyer, baker, shop = scene
    other = world.person("نور")
    claim = world.deal(baker, baker.sell(shop), buyer)
    hers = other.open_shop(name="بقالة نور", kind="grocery")["id"]
    world.deal(other, other.sell(hers), buyer)
    _take_out(baker, _only(baker, side="seller"))
    admin = world.admin()
    invoice = _only(baker, side="seller")
    for q in (invoice["code"], claim["record_no"], "فرن الحي"):
        found = admin.get("/admin/invoices", q=q)["items"]
        assert [one["id"] for one in found] == [invoice["id"]], q
        assert found[0]["pulls"][0]["name"] == "أحمد تجربة"
    assert len(admin.get("/admin/invoices")["items"]) == 2
    refused(baker.request("GET", "/admin/invoices"), "FORBIDDEN")
    log = admin.get("/admin/audit")["items"]
    assert "invoices_read" in {row["action"] for row in log}


@requires_db
def test_page_by_page(world: World, scene) -> None:
    buyer, baker, shop = scene
    bread = baker.sell(shop)
    for n in range(3):
        world.deal(baker, bread, world.person(f"زبون {n}"))
    first = baker.get("/invoices", side="seller", limit=2)
    rest = baker.get("/invoices", side="seller", limit=2, cursor=first["next_cursor"])
    numbers = [one["number"] for one in first["items"] + rest["items"]]
    assert numbers == ["000003", "000002", "000001"] and not rest["has_more"]


@requires_db
def test_who_leaves_takes_their_name_along(world: World, scene) -> None:
    buyer, baker, shop = scene
    world.deal(baker, baker.sell(shop), buyer)
    home = buyer.share(offer_type="sale", price="20.00", original_price="40.00", title="برغل")
    taker = world.person("سامر")
    world.deal(buyer, home, taker)
    ok(buyer.request("PATCH", "/users/me", json={"bill_to": {"name": "هدى التجربة"}}))
    gone = buyer.request("DELETE", "/users/me", json={"password": "demo12345"})
    assert gone.status_code == 204, gone.text
    theirs = _only(baker, side="seller")
    assert (theirs["buyer_name"], theirs["total"]) == ("—", "50.00")
    assert _only(taker)["seller"]["name"] == "—"
    assert _take_out(taker, _only(taker)).status_code == 200


@requires_db
def test_only_the_owner_says_what_stands_on_it(world: World, scene) -> None:
    _, baker, shop = scene
    helper = world.person("رامي")
    ok(baker.post(f"/providers/{shop}/members", {"email": helper.email}), 201)
    assert helper.get(f"/providers/{shop}")["billing"] == BILLING
    change = {"billing": {"legal_name": "غيري"}}
    refused(helper.request("PATCH", f"/providers/{shop}", json=change), "FORBIDDEN")
    left = ok(baker.request("PATCH", f"/providers/{shop}", json={"billing": {"tax_no": " 5 "}}))
    assert left["billing"] == {"legal_name": None, "register_no": None, "tax_no": "5"}
    none = ok(baker.request("PATCH", f"/providers/{shop}", json={"billing": None}))
    assert set(none["billing"].values()) == {None}
