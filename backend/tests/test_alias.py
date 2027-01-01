"""A name of one's own choice, which never hides anybody from the record (contract 14.2)."""

from __future__ import annotations

import json
import uuid
from typing import Any

import pytest
from sqlalchemy import text

from app.db.session import SessionLocal, engine
from app.models import PartySnapshot
from app.services import custody
from tests.conftest import requires_db
from tests.world import Person, World, number_now, ok, refused

pytestmark = requires_db
HERE = {"lat": 33.5138, "lng": 36.2765}


def _alias(person: Person, name: str | None) -> Any:
    return person.request("PATCH", "/users/me", json={"alias": name})


def _say(person: Person, claim: dict[str, Any], words: str) -> Any:
    talk = person.post("/conversations", {"claim_id": claim["id"]}).json()
    message = {"client_id": str(uuid.uuid4()), "content": words}
    ok(person.post(f"/conversations/{talk['id']}/messages", message), 201)
    return talk


def test_setting_changing_and_removing(world: World, travel) -> None:
    samia = world.person("سامية")
    me = samia.get("/users/me")
    assert (me["alias"], me["alias_change_from"], me["verified"]) == (None, None, False)
    me = ok(_alias(samia, " أم  الخير "))
    assert me["alias"] == "أم  الخير" and me["first_name"] == "سامية"
    opens = me["alias_change_from"]
    ok(_alias(samia, "أم  الخير"))  # the same again is no change
    assert refused(_alias(samia, "الجارة"), "ALIAS_TOO_SOON") == {"until": opens}
    ok(_alias(samia, None))  # leaving it is always possible
    refused(_alias(samia, "الجارة"), "ALIAS_TOO_SOON")
    travel(days=30, minutes=1)
    assert samia.get("/users/me")["alias_change_from"] is None
    assert ok(_alias(samia, "الجارة"))["alias"] == "الجارة"


@pytest.mark.parametrize(
    ("name", "reason"),
    [
        ("سامية 0944123456", "digits"),
        ("سامية ٠٩٤٤١", "digits"),
        ("سوسو 09 44-1 2", "digits"),
        ("t.me/samia", "link"),
        ("samia@home", "link"),
        ("samia.com", "link"),
        ("Admin", "role"),
        ("The Adm1n", "role"),
        ("s u p p o r t", "role"),
        ("الإدارة", "role"),
        ("إدارة التطبيق", "role"),
        ("دعم", "role"),
        ("موثّق", "role"),
        ("Verified Samia", "role"),
        ("اكلة قريبة", "role"),
        ("AKLE QARIBE", "role"),
        ("كلب", "rude"),
        ("يا كلب", "rude"),
        ("ياحمار", "rude"),
        ("الحمار الكبير", "rude"),
        ("حـمـار", "rude"),
        ("ح م ا ر", "rude"),
        ("ح.م.ا.ر", "rude"),
        ("كلللب", "rude"),
        ("غبيّة", "rude"),
        ("Stupid Samia", "rude"),
        ("1d10t", "rude"),
        ("b.i.t.c.h", "rude"),
        ("7mar", "rude"),
        ("فُرن الحيّ", "business"),
        ("الفرن الحي", "business"),
    ],
)
def test_names_that_are_refused(world: World, monkeypatch, name: str, reason: str) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "app_name_ar", "أكلة قريبة")
    monkeypatch.setattr(settings, "app_name_en", "Akle Qaribe")
    owner, samia = world.person("أحمد"), world.person("سامية")
    shop = owner.open_shop(name="فرن الحي")
    if reason == "business":
        ok(_alias(owner, name))  # as long as nobody has checked that business
        world.approve(owner, shop["id"])
    assert refused(_alias(samia, name), "ALIAS_NOT_ALLOWED") == {"reason": reason}
    assert samia.get("/users/me")["alias"] is None


ORDINARY = "|".join(
    [
        "أبو 7 نجوم|سامية 1990|Samia S.|فرن|دعاء|أم دعاء|كسرى|زبيدة|زبدة البيت|خراط حلب|إبراهيم|كلبشة",
        "نيكول|دومينيك|صادق حبة|حبة البركة|زقاق الياسمين|مختار الحارة|أبو حمزة|سفانة|وسام|نبيل|عرسان",
        "Kshitij|Cassandra|Essex|Massoud|Dick|Hassan|Scunthorpe|Assaf|Sussex|As-Salihiyah|As-Sanamayn",
        "أم كلثوم|قذافي|نصار|كذا وكذا",
    ]
).split("|")


@pytest.mark.parametrize("name", ORDINARY)
def test_ordinary_names_are_fine(world: World, name: str) -> None:
    owner = world.person("أحمد")
    world.approve(owner, owner.open_shop(name="فرن الحي")["id"])
    assert ok(_alias(world.person("سامية"), name))["alias"] == name


def test_too_short_too_long_and_nothing_to_read(world: World) -> None:
    samia = world.person()
    for name in ("س", "س" * 31, "!!!", "\x00ab"):
        assert refused(_alias(samia, name), "VALIDATION_ERROR")["field"] == "alias"


# --- Item 31 ------------------------------------------------------------------
def test_the_alias_stands_everywhere_and_the_record_keeps_the_name(world: World) -> None:
    layla, samia, reem = world.person("ليلى"), world.person("سامية"), world.person("ريم")
    ok(_alias(layla, "بيت الكرم"))
    ok(_alias(samia, "جارة الياسمين"))
    ok(_alias(reem, "نجمة"))

    # The giver's name on the card, for everybody.
    listing = layla.share()
    card = ok(world.look("/listings", params=HERE))["items"][0]
    assert card["provider"]["name"] == "بيت الكرم"
    home = ok(world.look(f"/providers/{card['provider']['id']}"))
    assert home["name"] == "بيت الكرم" and home["trust"]["alias"] is True

    # Between the two of them: claim, notices, messages, the handover.
    claim = samia.claim(listing)
    ok(layla.act(claim, "accept"))
    assert layla.see(claim)["counterparty"]["first_name"] == "جارة الياسمين"
    assert layla.see(claim)["counterparty"]["trust"]["alias"] is True
    assert samia.see(claim)["counterparty"]["first_name"] == "بيت الكرم"
    talk = _say(samia, claim, "مرحبا")
    _say(layla, claim, "أهلين")
    ok(layla.finish(claim, "live_type", number=number_now(claim)))
    ok(samia.act(claim, "report", {"kind": "behaviour"}), 201)
    ok(samia.post("/blocks", {"claim_id": claim["id"]}), 201)

    # At a business: staff who hand over, and the list of them.
    shop = layla.open_shop()
    ok(layla.post(f"/providers/{shop['id']}/members", {"email": reem.email}), 201)
    bread = layla.sell(shop["id"])
    bought = world.person("زبون").claim(bread)
    ok(reem.finish(bought, "live_type", number=number_now(bought)))

    said = ""
    for person in (layla, samia, reem):
        others = {"ليلى", "سامية", "ريم"} - {person.first_name}
        for path in (
            "/claims?role=giver",
            "/claims?role=receiver",
            "/conversations",
            "/users/me/notices",
            "/blocks",
            "/listings?lat=33.5138&lng=36.2765",
            f"/claims/{claim['id']}",
            f"/conversations/{talk['id']}/messages",
            f"/providers/{shop['id']}/members",
        ):
            answer = person.request("GET", path)
            if answer.status_code == 200:
                shown = json.dumps(answer.json(), ensure_ascii=False)
                said += shown
                assert not [name for name in others if name in shown], (path, shown)
    for name in ("بيت الكرم", "جارة الياسمين", "نجمة"):
        assert name in said
    staff = layla.get(f"/providers/{shop['id']}/members")
    assert {(m["first_name"], m["last_name"]) for m in staff} >= {("نجمة", "")}

    # Administrators see both, in the trace, the search and the reports.
    admin = world.admin()
    trace = admin.get("/admin/trace", listing_id=listing["id"])
    assert trace["chain_valid"] is True
    handed = next(e for e in trace["events"] if e["event"] == "handed_over")
    assert (handed["giver"]["name"], handed["giver"]["alias"]) == ("ليلى تجربة", "بيت الكرم")
    assert (handed["receiver"]["name"], handed["receiver"]["alias"]) == (
        "سامية تجربة",
        "جارة الياسمين",
    )
    assert trace["takers"][0]["person"]["alias"] == "جارة الياسمين"
    for words in ("جارة الياسمين", "سامية"):
        hits = admin.get("/admin/search", q=words)["hits"]
        assert "سامية تجربة (جارة الياسمين)" in {hit["title"] for hit in hits}, words
    reporter = admin.get("/admin/reports", kind="behaviour")["items"][0]["reporter"]
    assert (reporter["first_name"], reporter["alias"]) == ("سامية", "جارة الياسمين")


def test_the_trace_names_somebody_who_only_asked(world: World) -> None:
    layla, samia = world.person("ليلى"), world.person("سامية")
    ok(_alias(samia, "جارة الياسمين"))
    listing = layla.share()
    assert samia.claim(listing)["state"] == "awaiting_giver"
    person = world.admin().get("/admin/trace", listing_id=listing["id"])["takers"][0]["person"]
    assert (person["name"], person["alias"]) == ("سامية تجربة", "جارة الياسمين")


def test_a_message_is_announced_under_the_alias(world: World) -> None:
    layla, samia, _, claim = world.agreed()
    ok(_alias(samia, "الجارة"))
    _say(samia, claim, "مرحبا")
    with engine.connect() as connection:
        told = connection.execute(text("SELECT data FROM notices WHERE type = 'message_new'"))
        assert [row.data["name"] for row in told] == ["الجارة"]


def test_offers_already_posted_follow_at_once(world: World) -> None:
    layla = world.person("ليلى")
    listing = layla.share()
    path = f"/listings/{listing['id']}"
    names = [ok(world.look(path))["provider"]["name"]]
    for alias in ("بيت الكرم", None):
        ok(_alias(layla, alias))
        names.append(ok(world.look(path))["provider"]["name"])
    assert names == [None, "بيت الكرم", None]


# --- The custody record -------------------------------------------------------
def test_the_digest_of_somebody_without_an_alias_is_the_old_one(world: World) -> None:
    """Rows written before aliases existed must stay valid, so nothing may be added."""
    import hashlib
    import hmac

    salt = b"0123456789abcdef"
    person = PartySnapshot(
        first_name="ليلى", last_name="تجربة", phone="+963944000000", email=None, salt=salt
    )
    old = '["ليلى","تجربة","+963944000000",null]'
    digest = custody._digest(salt, person)
    assert digest == hmac.new(salt, old.encode(), hashlib.sha256).digest()
    person.alias = "أم الخير"
    assert custody._digest(salt, person) != digest


def test_nobody_can_change_an_alias_in_the_record(world: World) -> None:
    samia = world.person("سامية")
    ok(_alias(samia, "الجارة"))
    layla = world.person("ليلى")
    listing = layla.share()
    world.deal(layla, listing, samia)
    admin = world.admin()
    assert admin.get("/admin/trace", listing_id=listing["id"])["chain_valid"] is True
    with engine.begin() as connection:
        connection.execute(text("SET LOCAL session_replication_role = replica"))
        connection.execute(
            text("UPDATE party_snapshots SET alias = 'غيره' WHERE alias IS NOT NULL")
        )
    assert admin.get("/admin/trace", listing_id=listing["id"])["chain_valid"] is False
    with pytest.raises(Exception, match="party_snapshots|contacts|erase"), engine.begin() as c:
        c.execute(text("UPDATE party_snapshots SET alias = 'ثالث' WHERE alias IS NOT NULL"))


def test_deleting_the_account_erases_the_alias_everywhere_but_there(world: World) -> None:
    layla = world.person("ليلى")
    world.approve(layla)
    ok(_alias(layla, "بيت الكرم"))
    listing = layla.share()
    world.deal(layla, listing, world.person())
    ok(layla.request("DELETE", "/users/me", json={"password": "demo12345"}), 204)
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM users WHERE alias IS NOT NULL")) == 0
        assert (
            connection.scalar(text("SELECT count(*) FROM listings WHERE provider_name IS NOT NULL"))
            == 0
        )
        assert connection.scalar(text("SELECT count(*) FROM verifications")) == 0
    trace = world.admin().get("/admin/trace", listing_id=listing["id"])
    assert trace["chain_valid"] is True
    handed = next(e for e in trace["events"] if e["event"] == "handed_over")
    assert handed["giver"]["alias"] == "بيت الكرم"
    with SessionLocal() as db:
        assert db.query(PartySnapshot).filter_by(alias="بيت الكرم").count() == 1
