"""The demo data (docs/CONTRACT.md section 13)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy import func, select

from app.core import clock
from app.core.config import settings
from app.db import demo
from app.db.demo_data import FACTORY, PHOTOS
from app.geo import GOVERNORATES
from app.models import (
    Claim,
    CustodyEvent,
    Listing,
    MarketFact,
    MarketGroup,
    MarketMonth,
    Media,
    PaidForward,
    Product,
    ProductName,
    Provider,
    ProviderMember,
    SearchFact,
    User,
    Verification,
)
from app.services import insights, trust, verification
from tests.conftest import requires_db

pytestmark = requires_db


def _count(db, model) -> int:
    return int(db.scalar(select(func.count()).select_from(model)))


def _login(client, phone: str, password: str = demo.PASSWORD):
    return client.post("/api/v1/auth/login", json={"identifier": phone, "password": password})


def test_every_governorate_has_offers_and_the_stories_are_there(db, client, monkeypatch):
    monkeypatch.setattr(settings, "seed_admin_password", "admin12345")
    result = demo.fill(db)
    assert len(result["live"]) == 14
    assert min(result["live"].values()) >= 10
    for governorate in result["live"]:
        kinds = db.scalars(
            select(Listing.offer_type).where(Listing.governorate == governorate).distinct()
        )
        assert set(kinds) == {"sale", "free"}

    tokens = _login(client, "+963900000000", "admin12345").json()
    me = client.get(
        "/api/v1/users/me", headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )
    assert (me.json()["role"], me.json()["email"]) == ("admin", "admin@example.com")
    for number in range(1, 6):
        assert _login(client, f"+96390000000{number}").status_code == 200

    samia = db.scalars(select(User).where(User.phone == "+963900000002")).one()
    claim = db.scalars(select(Claim).where(Claim.claimant_id == samia.id)).one()
    assert claim.state == "reserved"

    bakery = db.scalars(select(Provider).where(Provider.name == "فرن الشهباء")).one()
    helpers = db.scalars(
        select(User.phone)
        .join(ProviderMember, ProviderMember.user_id == User.id)
        .where(ProviderMember.provider_id == bakery.id, User.id != bakery.owner_id)
    ).all()
    assert helpers == ["+963900000004"]

    batch = db.scalars(select(Listing).where(Listing.title == FACTORY.title)).one()
    assert (batch.qty_total, batch.governorate) == (400, "SY-RD")
    done = db.scalars(select(Claim).where(Claim.listing_id == batch.id)).all()
    assert len(done) == 6 and {claim.state for claim in done} == {"completed"}
    assert {claim.method for claim in done} == {"qr", "live_type", "pickup_code", "attest"}
    recorded = dict(
        db.execute(
            select(CustodyEvent.event, func.count())
            .where(CustodyEvent.listing_id == batch.id)
            .group_by(CustodyEvent.event)
        )
        .tuples()
        .all()
    )
    assert (recorded["handed_over"], recorded["attested"], recorded["confirmed"]) == (4, 2, 1)


def test_there_is_something_to_see_of_section_14(db):
    demo.fill(db)
    providers = {p.name: p for p in db.scalars(select(Provider).where(Provider.name.is_not(None)))}
    owner = db.get_one(User, providers["فرن الشهباء"].owner_id)
    assert trust.of_provider(providers["فرن الشهباء"], owner)["badge"] == "trusted"
    marks = {name: p.checked_at is not None for name, p in providers.items()}
    assert set(marks.values()) == {True, False}
    late = [
        p
        for p in providers.values()
        if (by := verification.verify_by(p)) and by < clock.utcnow() + timedelta(days=4)
    ]
    assert len(late) == 1
    waiting = db.scalars(select(Verification).where(Verification.state == "pending")).all()
    assert len(waiting) == 1 and waiting[0].media_ids
    aliases = db.scalars(select(User.alias).where(User.alias.is_not(None))).all()
    assert set(aliases) == {"جارة الياسمين", "أم الخير"}

    (gift,) = db.scalars(select(Listing).where(Listing.paid_forward))
    assert (gift.status, gift.qty_total, gift.offer_type) == ("active", 5, "free")
    assert db.scalars(select(PaidForward.state)).all() == ["received"]

    assert _count(db, Product) == 15
    raw = db.scalar(select(func.count()).where(ProductName.state == "new"))
    assert raw is not None and raw > 10
    linked = select(func.count()).where(Listing.product_id.is_not(None))
    assert (db.scalar(linked) or 0) > 20

    today = clock.today()
    shown = insights.overview(db, today - timedelta(days=45), today, None, None)
    assert shown["rows"] > 300
    assert len(shown["unmet_searches"]) == 50 and len(shown["by_day"]) >= 45
    last = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
    admin = db.scalars(select(User).where(User.role == "admin")).one()
    lines = insights.export(db, admin, last, today, "category").splitlines()
    assert len(lines) > 3


def test_a_second_run_adds_nothing(db):
    demo.fill(db)
    models: tuple[type[Any], ...] = (
        User,
        Provider,
        Listing,
        Claim,
        CustodyEvent,
        Verification,
        Media,
        PaidForward,
    )
    models += (Product, ProductName, MarketFact, MarketGroup, MarketMonth, SearchFact)
    before = [_count(db, model) for model in models]
    demo.fill(db)
    assert [_count(db, model) for model in models] == before


@pytest.mark.parametrize("days", [1, 9])
def test_offers_that_ran_out_are_posted_again(db, travel, days):
    demo.fill(db)
    people = _count(db, User)
    travel(days=days)
    result = demo.fill(db)
    assert len(result["live"]) == 14 and min(result["live"].values()) >= 10
    assert result["samia"] == "accepted and open"
    assert result["takers"] == 6
    assert _count(db, User) == people
    paid = select(Listing).where(Listing.paid_forward, Listing.pickup_end > clock.utcnow())
    assert len(db.scalars(paid).all()) == 1


def test_production_is_refused(monkeypatch, capsys):
    monkeypatch.setattr(settings, "app_env", "production")
    with pytest.raises(SystemExit) as stopped:
        demo.main()
    assert "Refusing" in str(stopped.value)


@requires_db
def test_the_website_lends_its_photographs_and_streets(db) -> None:
    result = demo.fill(db, demo.WEBSITE)
    assert set(result["live"]) == set(GOVERNORATES)
    shown = db.scalars(select(Listing.title).where(func.cardinality(Listing.media_ids) > 0))
    assert set(shown) == set(PHOTOS)
    named = db.scalar(select(func.count()).where(Provider.street_key.is_not(None)))
    shops = db.scalar(select(func.count()).where(Provider.kind != "individual"))
    assert shops == 58 and named >= 15, "the packs know the middle of the cities"
    before = db.scalar(select(func.count(Media.id)))
    demo.fill(db, demo.WEBSITE)
    assert db.scalar(select(func.count(Media.id))) == before
