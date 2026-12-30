"""The demo data (docs/CONTRACT.md section 13)."""

from __future__ import annotations

import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.db import demo
from app.db.demo_data import FACTORY
from app.models import Claim, CustodyEvent, Listing, Provider, ProviderMember, User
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
    assert (me.json()["role"], me.json()["email"]) == ("admin", "admin@localmarket.dev")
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


def test_a_second_run_adds_nothing(db):
    demo.fill(db)
    before = [_count(db, model) for model in (User, Provider, Listing, Claim, CustodyEvent)]
    demo.fill(db)
    assert [_count(db, m) for m in (User, Provider, Listing, Claim, CustodyEvent)] == before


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


def test_production_is_refused(monkeypatch, capsys):
    monkeypatch.setattr(settings, "app_env", "production")
    with pytest.raises(SystemExit) as stopped:
        demo.main()
    assert "Refusing" in str(stopped.value)
