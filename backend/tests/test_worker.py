"""The background process: deadlines, sending, sweeping."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from sqlalchemy import text

from app import worker
from app.core import clock, proof
from app.core.config import settings
from app.db.session import SessionLocal, engine
from app.providers.push import PushMessage, PushOutcome
from app.reference import NoticeType
from app.services import jobs, lifecycle, notices, texts
from tests.conftest import TEST_DATABASE_URL, requires_db
from tests.world import World, in_minutes, number_now, ok

pytestmark = requires_db


def _scalar(sql: str, **params: Any) -> Any:
    with engine.connect() as connection:
        return connection.scalar(text(sql), params)


def _do(sql: str, **params: Any) -> None:
    with engine.begin() as connection:
        connection.execute(text(sql), params)


@pytest.fixture
def pool():
    with ThreadPoolExecutor(4) as threads:
        yield threads


# --- Deadlines ----------------------------------------------------------------
def test_overdue_claims_end_without_anybody_looking(world: World, travel) -> None:
    _, receiver, listing, claim = world.agreed()
    waiting = world.person("ريم").claim(world.person("هدى").share())
    with SessionLocal() as db:
        assert worker.end_overdue_claims(db) == 0
    travel(minutes=71)
    with SessionLocal() as db:
        assert worker.end_overdue_claims(db) == 2
    with engine.connect() as connection:  # an open one would hold up the next test
        rows = connection.execute(text("SELECT id::text, state || ' ' || end_reason FROM claims"))
        states: dict[str, str] = dict(rows.all())
    assert states == {
        claim["id"]: "expired receiver_no_show",
        waiting["id"]: "expired giver_silent",
    }
    assert _scalar("SELECT status FROM listings WHERE id = :i", i=listing["id"]) == "active"
    assert receiver.get("/users/me")["unread_notices"] >= 1


def test_one_broken_listing_does_not_hold_up_the_others(world: World, travel, monkeypatch) -> None:
    claims = [world.person().claim(world.person("ليلى").share()) for _ in range(3)]
    travel(minutes=20)
    real, broken = lifecycle.expire_overdue, uuid.UUID(claims[0]["listing"]["id"])

    def sometimes(db: Any, listing: Any) -> None:
        if listing.id == broken:
            raise RuntimeError("a bug")
        real(db, listing)

    monkeypatch.setattr(lifecycle, "expire_overdue", sometimes)
    with SessionLocal() as db:
        assert worker.end_overdue_claims(db) == 2


def test_old_listings_expire(world: World, travel) -> None:
    giver = world.person("ليلى")
    short, long = giver.share(pickup_end=in_minutes(30)), giver.share(pickup_end=in_minutes(90))
    travel(minutes=31)
    with SessionLocal() as db:
        assert worker.end_old_listings(db) == 1
        assert worker.end_old_listings(db) == 0
    statuses = [
        _scalar("SELECT status FROM listings WHERE id = :i", i=x["id"]) for x in (short, long)
    ]
    assert statuses == ["expired", "active"]


# --- Jobs ---------------------------------------------------------------------
def test_jobs_run_once_even_with_many_workers(clean_tables, monkeypatch, pool) -> None:
    ran: list[int] = []
    monkeypatch.setitem(jobs._KINDS, "note", lambda db, job: ran.append(job.payload["n"]))
    with SessionLocal() as db:
        for n in range(60):
            notices.enqueue(db, "note", {"n": n})
        db.commit()

    def work(_: int) -> None:
        with SessionLocal() as db:
            while taken := jobs.lease(db, 5):
                for job_id in taken:
                    assert jobs.run(job_id)

    list(pool.map(work, range(4)))
    assert sorted(ran) == list(range(60))
    assert _scalar("SELECT count(*) FROM jobs") == 0


def test_a_job_of_a_dead_worker_comes_back(clean_tables, travel) -> None:
    with SessionLocal() as db:
        notices.enqueue(db, "code", {"code_id": str(uuid.uuid4())})
        db.commit()
        assert len(jobs.lease(db, 5)) == 1
        assert jobs.lease(db, 5) == []
        travel(seconds=91)
        assert len(jobs.lease(db, 5)) == 1


def test_failing_jobs_wait_longer_each_time_then_die(clean_tables, monkeypatch, travel) -> None:
    def broken(db: Any, job: Any) -> None:
        raise ConnectionError("smtp://somebody:secret@mail")

    monkeypatch.setitem(jobs._KINDS, "code", broken)
    with SessionLocal() as db:
        notices.enqueue(db, "code", {})
        db.commit()
        waits = []
        for _ in range(jobs.MAX_ATTEMPTS):
            (job_id,) = jobs.lease(db, 1)
            assert jobs.run(job_id) is False
            wait = _scalar("SELECT extract(epoch FROM run_at - :n) FROM jobs", n=clock.utcnow())
            waits.append(round(float(wait)))
            travel(hours=1, seconds=1)
        assert waits[:5] == [10, 20, 40, 80, 160]
        assert jobs.lease(db, 1) == []
    error = _scalar("SELECT last_error FROM jobs WHERE dead_at IS NOT NULL")
    assert error == "ConnectionError", "never the message, which may hold a secret"


# --- Codes --------------------------------------------------------------------
class _Mailbox:
    def __init__(self) -> None:
        self.sent: list[tuple[str, ...]] = []

    def send(self, *parts: str) -> None:
        self.sent.append(parts)


@pytest.mark.parametrize(("locale", "word"), [("ar", "رمز التسجيل"), ("en", "Your sign-up code")])
def test_sign_up_sends_the_code_by_email(client, clean_tables, monkeypatch, locale, word) -> None:
    mailbox = _Mailbox()
    monkeypatch.setattr(settings, "email_provider", "smtp")
    monkeypatch.setattr(jobs, "email", lambda: mailbox)
    form = {
        "first_name": "ليلى",
        "last_name": "ح",
        "phone": "0944000001",
        "email": "layla@example.com",
        "password": "demo12345",
        "locale": locale,
        "channel": "email",
    }
    answer = ok(client.post("/api/v1/auth/signup", json=form), 201)
    assert answer["dev_code"] is None
    with SessionLocal() as db:
        (job_id,) = jobs.lease(db, 5)
    assert jobs.run(job_id)
    ((to, subject, body),) = mailbox.sent
    code = proof.account_code(_scalar("SELECT id FROM account_codes"))
    assert to == "layla@example.com" and word in subject and f"\n{code}\n" in body


@pytest.mark.parametrize("locale", ["ar", "en"])
def test_the_sign_in_mail_has_a_button(client, clean_tables, monkeypatch, travel, locale) -> None:
    import base64

    def mail() -> tuple[str, ...]:
        mailbox = _Mailbox()
        monkeypatch.setattr(jobs, "email", lambda: mailbox)
        body = {"email": "Layla.H@example.com", "locale": locale}
        answer = ok(client.post("/api/v1/auth/email/start", json=body), 202)
        assert answer["dev_code"] is None
        with SessionLocal() as db:
            (job_id,) = jobs.lease(db, 5)
        assert jobs.run(job_id)
        ((to, subject, text, page),) = mailbox.sent
        newest = "SELECT id FROM sign_in_codes ORDER BY id DESC LIMIT 1"
        code = proof.account_code(_scalar(newest))
        assert to == "Layla.H@example.com" and code in subject and f"\n{code}\n" in text
        return code, text, page

    monkeypatch.setattr(settings, "email_provider", "smtp")
    monkeypatch.setattr(settings, "site_url", "https://www.example.com/")
    code, text, page = mail()
    start = "https://www.example.com/account.html#go="
    ticket = text.split(start)[1].split()[0]
    said = base64.urlsafe_b64decode(ticket + "=" * (-len(ticket) % 4)).decode()
    assert said == f"{code}Layla.H@example.com"
    assert page.count(f'href="{start}{ticket}"') == 1 and code in page
    assert "http" not in page.replace(start, ""), "nothing is loaded from anywhere"
    travel(minutes=2)
    monkeypatch.setattr(settings, "site_url", "")
    code, text, page = mail()
    assert "http" not in text and page is None, "no address of ours is known: only the code"


def test_a_code_that_ran_out_is_not_sent(client, clean_tables, monkeypatch, travel) -> None:
    mailbox = _Mailbox()
    monkeypatch.setattr(settings, "email_provider", "smtp")
    monkeypatch.setattr(jobs, "email", lambda: mailbox)
    form = {
        "first_name": "ليلى",
        "last_name": "ح",
        "phone": "0944000001",
        "email": "layla@example.com",
        "password": "demo12345",
        "channel": "email",
    }
    ok(client.post("/api/v1/auth/signup", json=form), 201)
    travel(minutes=11)
    with SessionLocal() as db:
        (job_id,) = jobs.lease(db, 5)
    assert jobs.run(job_id) and mailbox.sent == []


# --- Push ---------------------------------------------------------------------
class _Phones:
    def __init__(self, *outcomes: PushOutcome) -> None:
        self.outcomes = list(outcomes)
        self.sent: list[PushMessage] = []

    def send(self, messages: list[PushMessage]) -> list[PushOutcome]:
        self.sent += messages
        return [self.outcomes.pop(0) if self.outcomes else PushOutcome.sent for _ in messages]


@pytest.fixture
def phones(monkeypatch):
    service = _Phones()
    monkeypatch.setattr(settings, "push_provider", "expo")
    monkeypatch.setattr(jobs, "push", lambda: service)
    return service


def _device(person: Any, token: str) -> None:
    body = {"platform": "android", "token": token}
    ok(person.request("PUT", "/users/me/device", json=body), 204)


def _run_all() -> list[bool]:
    with SessionLocal() as db:
        return [jobs.run(job_id) for job_id in jobs.lease(db, 50)]


def test_a_claim_rings_on_every_phone_of_the_giver(world: World, phones) -> None:
    giver, receiver = world.person("ليلى"), world.person()
    _device(giver, "phone-1")
    _device(giver, "phone-2")
    claim = receiver.claim(giver.share())
    assert _run_all() == [True]
    assert {m.token for m in phones.sent} == {"phone-1", "phone-2"}
    message = phones.sent[0]
    assert message.body == "سامية بدو: مجدرة. اقبل أو اعتذر."
    assert message.data["type"] == "claim_awaiting" and message.data["claim_id"] == claim["id"]
    assert "الياسمين" not in str(phones.sent), "no address on a lock screen"


def test_failed_phones_try_again_and_dead_ones_are_forgotten(world: World, phones, travel) -> None:
    giver, receiver = world.person("ليلى"), world.person()
    for name in ("a", "b", "c"):
        _device(giver, name)
    phones.outcomes = [PushOutcome.sent, PushOutcome.unregistered, PushOutcome.failed]
    receiver.claim(giver.share())
    assert _run_all() == [False]
    assert _scalar("SELECT count(*) FROM devices") == 2
    failed = phones.sent[2].token
    phones.sent.clear()
    travel(seconds=11)
    assert _run_all() == [True]
    assert [m.token for m in phones.sent] == [failed]


def test_old_or_read_news_does_not_ring(world: World, phones, travel) -> None:
    giver, receiver = world.person("ليلى"), world.person()
    _device(giver, "phone-1")
    receiver.claim(giver.share())
    travel(hours=2)
    assert _run_all() == [True] and phones.sent == []


def test_a_phone_belongs_to_whoever_signed_in_last(world: World, phones) -> None:
    first, second = world.person("ليلى"), world.person("ريم")
    _device(first, "shared-phone")
    _device(second, "shared-phone")
    world.person().claim(first.share())
    _run_all()
    assert phones.sent == []


def test_every_notice_has_words_in_both_languages() -> None:
    from typing import get_args

    data = {"title": "مجدرة", "name": "سامية", "state": "verified"}
    data |= {"company_ar": "شركة التجربة", "company_en": "Example Shipping"}
    states = {
        "paid_shop": ("asked", "agreed", "sent", "cancelled", "left"),
        "paid_payer": ("agreed", "declined", "missing", "received", "returned"),
        "turn_ready": ("reserved", "awaiting_giver"),
        "shipping": ("changed", "sent", "returned", "late", "ask"),
    }
    for kind in get_args(NoticeType):
        for state in states.get(kind, ("verified",)):
            for locale in ("ar", "en"):
                title, body = texts.push(
                    kind, locale, {**data, "state": state, "left": 3, "count": 3}
                )
                assert title and body and "{" not in title + body
        assert texts.push(kind, "ar", {"state": states.get(kind, ("rejected",))[0]})[0]
    assert "مجدرة" not in " ".join(texts.push("food_hold", "ar", data)), "neutral on purpose"
    assert texts.push("food_warning", "en", {"note_en": "Throw it away"})[1] == "Throw it away"


# --- Sweeping -----------------------------------------------------------------
def test_sweeping_keeps_what_matters(world: World, travel, client) -> None:
    giver, receiver, _, claim = world.agreed()
    open_claim = world.person("ريم").claim(world.person("هدى").share())
    for one in (claim, open_claim):
        _do(
            "INSERT INTO handover_presence (claim_id, pin_ready, last_issued_step)"
            " VALUES (:c, false, 0)",
            c=one["id"],
        )
    ok(giver.finish(claim, "live_type", number=number_now(claim)))
    form = {
        "first_name": "عابر",
        "last_name": "س",
        "phone": "0944000001",
        "email": "x@example.com",
        "password": "demo12345",
        "channel": "email",
    }
    ok(client.post("/api/v1/auth/signup", json=form), 201)
    with SessionLocal() as db:
        first = worker.sweep(db)
    assert first["presence"] == 1 and first["signups"] == 0
    assert _scalar("SELECT claim_id::text FROM handover_presence") == open_claim["id"]
    travel(days=8)
    with SessionLocal() as db:
        assert worker.sweep(db)["signups"] == 1
    assert _scalar("SELECT count(*) FROM users WHERE verified_at IS NULL") == 0
    travel(days=91)
    with SessionLocal() as db:
        worker.sweep(db)
    assert _scalar("SELECT count(*) FROM notices") == _scalar("SELECT count(*) FROM sessions") == 0
    assert _scalar("SELECT count(*) FROM custody_events WHERE event = 'handed_over'") == 1
    assert _scalar("SELECT count(*) FROM users") == 4


def test_contacts_may_be_forgotten_after_some_days(world: World, travel, monkeypatch) -> None:
    giver, _, listing, claim = world.agreed()
    ok(giver.finish(claim, "live_type", number=number_now(claim)))
    monkeypatch.setattr(settings, "custody_contact_days", 30)
    travel(days=29)
    with SessionLocal() as db:
        assert worker.sweep(db)["contacts"] == 0
    travel(days=2)
    with SessionLocal() as db:
        assert worker.sweep(db)["contacts"] == 2
    trace = world.admin().get("/admin/trace", listing_id=listing["id"])
    assert trace["chain_valid"] is True, "the names and the chain stay provable"
    handed = trace["events"][-1]
    assert handed["giver"] == {
        "user_id": str(giver.id),
        "name": "ليلى تجربة",
        "alias": None,
        "phone": None,
    }


# --- The process --------------------------------------------------------------
def test_the_loop_survives_a_broken_duty(clean_tables, monkeypatch) -> None:
    loop = worker.Worker()

    def broken(_: Any) -> None:
        raise ConnectionError("database restarts")

    loop._duties = [(0, broken), (0, worker.beat)]
    loop._next = [0.0, 0.0]
    loop.step()
    assert _scalar("SELECT seen_at FROM worker_beat") is not None


def test_the_real_process_starts_works_and_stops(world: World, client) -> None:
    giver = world.person("ليلى")
    listing = giver.share(pickup_end=in_minutes(60))
    _do(
        "UPDATE listings SET pickup_start = now() - interval '2 h', pickup_end = now() - interval '1 h'"
    )
    environment = {**os.environ, "DATABASE_URL": TEST_DATABASE_URL}
    process = subprocess.Popen(  # noqa: S603 - our own module
        [sys.executable, "-m", "app.worker"],
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    watchdog = threading.Timer(20, process.kill)
    watchdog.start()
    try:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            done = _scalar("SELECT status FROM listings WHERE id = :i", i=listing["id"])
            if done == "expired" and _scalar("SELECT seen_at FROM worker_beat"):
                break
            time.sleep(0.1)
        ready = ok(client.get("/health/ready"))
        assert ready["worker_last_seen"] and ready["jobs_dead"] == 0
        process.send_signal(signal.SIGTERM)
        output, _ = process.communicate(timeout=10)
    finally:
        watchdog.cancel()
        process.kill()
    assert process.returncode == 0, output
    assert "worker_stopped" in output and '"ERROR"' not in output
    assert done == "expired"
