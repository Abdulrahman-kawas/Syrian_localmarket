"""People and food for tests. Everything goes through the real API except sign-up, which
would hash a password for each of hundreds of people."""

from __future__ import annotations

import io
import itertools
import uuid
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from fastapi.testclient import TestClient
from PIL import Image

from app.core import clock, proof, security
from app.core.types import ts
from app.db.session import SessionLocal
from app.models import AuthSession, User

DAMASCUS = (33.5138, 36.2765)
ALEPPO = (36.2012, 37.1612)
_HASH = security.hash_password("demo12345")
_numbers = itertools.count(1)


def in_minutes(minutes: float) -> str:
    return ts(clock.utcnow() + timedelta(minutes=minutes))


@dataclass
class Person:
    client: TestClient
    id: uuid.UUID
    session_id: uuid.UUID
    phone: str
    email: str
    first_name: str
    extra: dict[str, str] = field(default_factory=dict)

    def request(self, method: str, path: str, **kwargs: Any) -> Any:
        # A fresh token each time, so that tests may travel through days.
        token = security.create_access_token(self.id, self.session_id)
        headers = {"Authorization": f"Bearer {token}", **self.extra, **kwargs.pop("headers", {})}
        return self.client.request(method, f"/api/v1{path}", headers=headers, **kwargs)

    def get(self, path: str, **params: Any) -> Any:
        return ok(self.request("GET", path, params=params))

    def post(self, path: str, json: Any = None, *, key: str | None = None) -> Any:
        headers = {"Idempotency-Key": key or str(uuid.uuid4())}
        return self.request("POST", path, json=json, headers=headers)

    # --- Giving ---------------------------------------------------------------
    def share(self, **changes: Any) -> Any:
        """Post a sakbeh from home."""
        return ok(self.post("/listings", sakbeh(**changes)), 201)

    def open_shop(self, **changes: Any) -> Any:
        body = {"name": "فرن الحي", "kind": "bakery", "lat": 33.5138, "lng": 36.2765}
        return ok(self.post("/providers", {**body, **changes}), 201)

    def sell(self, provider_id: str, **changes: Any) -> Any:
        return ok(self.post("/listings", offer(provider_id, **changes)), 201)

    # --- Taking ---------------------------------------------------------------
    def claim(self, listing: dict[str, Any], quantity: int = 1) -> Any:
        body = {"listing_id": listing["id"], "quantity": quantity}
        return ok(self.post("/claims", body), 201)

    def see(self, claim: dict[str, Any]) -> Any:
        return self.get(f"/claims/{claim['id']}")

    def act(self, claim: dict[str, Any], action: str, json: Any = None) -> Any:
        return self.post(f"/claims/{claim['id']}/{action}", json)

    def finish(self, claim: dict[str, Any], method: str, **proofs: Any) -> Any:
        return self.act(claim, "handover", event(method, **proofs))


def ok(response: Any, status: int = 200) -> Any:
    assert response.status_code == status, response.text
    return response.json() if response.content else None


def refused(response: Any, code: str) -> dict[str, Any]:
    """The details of an error answer, after checking its code."""
    assert response.status_code >= 400, response.text
    error = response.json()["error"]
    assert error["code"] == code, response.text
    details: dict[str, Any] = error["details"]
    return details


def event(method: str, **proofs: Any) -> dict[str, Any]:
    base = {
        "client_event_id": str(uuid.uuid4()),
        "method": method,
        "occurred_at": ts(clock.utcnow()),
    }
    return {**base, **proofs}


def sakbeh(**changes: Any) -> dict[str, Any]:
    body = {
        "offer_type": "free",
        "title": "مجدرة",
        "category": "cooked",
        "cooked_at": in_minutes(-60),
        "quantity": 1,
        "pickup_start": in_minutes(-1),
        "pickup_end": in_minutes(180),
        "lat": 33.513807,
        "lng": 36.276528,
        "address_note": "بناية الياسمين، طابق تالت",
    }
    return {**body, **changes}


def offer(provider_id: str, **changes: Any) -> dict[str, Any]:
    body = {
        "provider_id": provider_id,
        "offer_type": "sale",
        "title": "خبز عربي",
        "category": "bread",
        "price": "50.00",
        "original_price": "100.00",
        "quantity": 20,
        "pickup_start": in_minutes(-1),
        "pickup_end": in_minutes(300),
    }
    return {**body, **changes}


# --- What the receiver's phone computes ---------------------------------------
def number_now(claim: dict[str, Any], step: int | None = None) -> str:
    when = proof.step_of(clock.utcnow().timestamp()) if step is None else step
    return proof.live_number(proof.live_key(uuid.UUID(claim["id"])), when)


def qr_now(receiver: Person, claim: dict[str, Any], *, minutes_ago: float = 0) -> str:
    import base64

    kit = receiver.see(claim)["proof_kit"]

    def raw(text: str) -> bytes:
        return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))

    step = proof.step_of(clock.utcnow().timestamp() - minutes_ago * 60)
    return proof.qr_text(raw(kit["qr_token"]), raw(kit["live_key"]), step)


def other_number(right: str) -> str:
    """A wrong four-digit number with the same first digit."""
    return right[0] + f"{(int(right[1:]) + 7) % 1000:03d}"


class World:
    def __init__(self, client: TestClient) -> None:
        self.client = client
        self._onlooker: Person | None = None

    def look(self, path: str, params: Any = None) -> Any:
        """The answer to somebody who signed in and has nothing to do with anybody."""
        self._onlooker = self._onlooker or self.person("زائر")
        return self._onlooker.request("GET", path, params=params)

    def person(self, name: str = "سامية", *, role: str = "user", proven: str = "email") -> Person:
        number = next(_numbers)
        phone = f"+9639{number:08d}"
        now = clock.utcnow()
        with SessionLocal() as db:
            user = User(
                first_name=name,
                last_name="تجربة",
                phone=phone,
                email=f"p{number}@example.com",
                password_hash=_HASH,
                locale="ar",
                role=role,
                verified_at=now,
                email_verified_at=now if proven == "email" else None,
                phone_verified_at=now if proven == "whatsapp" else None,
                created_at=now,
            )
            db.add(user)
            db.flush()
            session = AuthSession(
                user_id=user.id, number=1, rotated_at=now, expires_at=now + timedelta(days=90)
            )
            db.add(session)
            db.commit()
            return Person(self.client, user.id, session.id, phone, user.email or "", name)

    def admin(self) -> Person:
        return self.person("مدير", role="admin")

    def deal(
        self, giver: Person, listing: dict[str, Any], taker: Person, quantity: int = 1
    ) -> dict[str, Any]:
        """The whole way from the claim to the handover, proven by the live number."""
        claim: dict[str, Any] = taker.claim(listing, quantity)
        if claim["state"] == "awaiting_giver":
            ok(giver.act(claim, "accept"))
        ok(giver.finish(claim, "live_type", number=number_now(claim)))
        return claim

    def picture(self, person: Person) -> str:
        """The id of an uploaded picture."""
        out = io.BytesIO()
        Image.new("RGB", (320, 240), "#8a5").save(out, "JPEG")
        file = {"file": ("sign.jpg", out.getvalue(), "image/jpeg")}
        made: str = ok(person.request("POST", "/media", files=file), 201)["id"]
        return made

    def approve(self, person: Person, provider_id: str | None = None) -> dict[str, Any]:
        """An administrator checked this person, or their business."""
        body: dict[str, Any] = {}
        if provider_id:
            ok(person.request("PATCH", f"/providers/{provider_id}", json={"phone": person.phone}))
            body = {"provider_id": provider_id, "media_ids": [self.picture(person)]}
        asked = ok(person.post("/verifications", body), 201)
        path = f"/admin/verifications/{asked['id']}/decide"
        row: dict[str, Any] = ok(self.admin().post(path, {"approve": True}))
        return row

    def agreed(self) -> tuple[Person, Person, dict[str, Any], dict[str, Any]]:
        """Layla shares a meal, Samia asks, Layla accepts."""
        giver, receiver = self.person("ليلى"), self.person("سامية")
        listing = giver.share()
        claim = receiver.claim(listing)
        ok(giver.act(claim, "accept"))
        return giver, receiver, listing, receiver.see(claim)
