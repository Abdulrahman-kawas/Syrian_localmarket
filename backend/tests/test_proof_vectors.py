"""docs/contract/vectors.json, which the mobile app is tested against as well."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

import pytest

from app.core import proof

_FILE = Path(__file__).resolve().parents[2] / "docs" / "contract" / "vectors.json"
VECTORS = json.loads(_FILE.read_text(encoding="utf-8"))
_ids = [vector["name"] for vector in VECTORS]


@pytest.fixture(params=VECTORS, ids=_ids)
def vector(request):
    return request.param


def _token(v: Any) -> bytes:
    body = proof.qr_body(
        v["kid"],
        uuid.UUID(v["claim_id"]),
        uuid.UUID(v["listing_id"]),
        v["quantity"],
        v["hold_expires_unix"],
    )
    assert body.hex() == v["qr_body_hex"]
    return proof.qr_token(body, bytes.fromhex(v["signing_seed_hex"]))


def test_every_field(vector) -> None:
    pepper = bytes.fromhex(vector["pepper_hex"])
    claim_id = uuid.UUID(vector["claim_id"])
    key = proof.live_key(claim_id, pepper)
    step = proof.step_of(vector["now_unix"])
    token = _token(vector)
    assert {
        "public_key_b64url": proof.b64url(
            proof.public_key(bytes.fromhex(vector["signing_seed_hex"]))
        ),
        "step": step,
        "live_key_hex": key.hex(),
        "live_key_b64url": proof.b64url(key),
        "live_number": proof.live_number(key, step),
        "live_number_next": proof.live_number(key, step + 1),
        "live_number_prev": proof.live_number(key, step - 1),
        "tiles": proof.tiles(key, step),
        "pickup_code": proof.pickup_code(claim_id, pepper),
        "qr_token_b64url": proof.b64url(token),
        "qr_mac_hex": proof.qr_mac(key, step).hex(),
        "qr_text": proof.qr_text(token, key, step),
    } == {
        name: vector[name]
        for name in vector
        if name
        not in ("name", "pepper_hex", "signing_seed_hex", "kid", "claim_id", "listing_id")
        + ("quantity", "hold_expires_unix", "now_unix", "qr_body_hex")
    }


def test_qr_reads_back(vector) -> None:
    seed = bytes.fromhex(vector["signing_seed_hex"])
    parsed = proof.parse_qr(vector["qr_text"], kid=vector["kid"], seed=seed)
    assert parsed is not None
    assert str(parsed.claim_id) == vector["claim_id"]
    assert str(parsed.listing_id) == vector["listing_id"]
    assert (parsed.quantity, parsed.hold_expires_unix, parsed.step) == (
        vector["quantity"],
        vector["hold_expires_unix"],
        vector["step"],
    )
    key = bytes.fromhex(vector["live_key_hex"])
    assert proof.qr_is_fresh(parsed, key, vector["step"] + 2)
    assert not proof.qr_is_fresh(parsed, key, vector["step"] + 3)


def test_one_changed_character_is_refused(vector) -> None:
    """Every position. The last 23 characters hold the live part, which is not signed:
    changing it must make the picture stale instead."""
    seed, text = bytes.fromhex(vector["signing_seed_hex"]), vector["qr_text"]
    key = bytes.fromhex(vector["live_key_hex"])
    for position in range(4, len(text)):
        changed = "A" if text[position] != "A" else "B"
        forged = text[:position] + changed + text[position + 1 :]
        parsed = proof.parse_qr(forged, kid=vector["kid"], seed=seed)
        if position < 4 + 104 * 8 // 5:
            assert parsed is None, position
        else:
            assert parsed is None or not proof.qr_is_fresh(parsed, key, vector["step"]), position


def test_other_key_or_key_id_is_refused() -> None:
    one, two = VECTORS
    seed = bytes.fromhex(one["signing_seed_hex"])
    assert proof.parse_qr(one["qr_text"], kid=2, seed=seed) is None
    assert proof.parse_qr(two["qr_text"], kid=2, seed=seed) is None


def test_the_step_turns_on_the_minute() -> None:
    key = bytes.fromhex(VECTORS[0]["live_key_hex"])
    assert proof.live_number(key, proof.step_of(1798390859)) == "9200"
    assert proof.live_number(key, proof.step_of(1798390860)) == "6670"


def test_a_leading_zero_survives() -> None:
    two = VECTORS[1]
    code = proof.pickup_code(uuid.UUID(two["claim_id"]), bytes.fromhex(two["pepper_hex"]))
    assert code == "069252"
