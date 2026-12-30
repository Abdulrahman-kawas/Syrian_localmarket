"""What every request goes through, and what the apps ask before anybody signs in."""

from __future__ import annotations

import gzip
import json

import pytest
from fastapi.testclient import TestClient

from app import __version__
from app.api.reference import active_counts
from app.core.config import settings
from app.main import app, create_app
from tests.conftest import requires_db
from tests.world import World

API = "/api/v1"


@pytest.mark.parametrize("prefix", ["", API])
def test_alive(client, prefix: str) -> None:
    assert client.get(f"{prefix}/health/live").json() == {"status": "ok", "version": __version__}


@requires_db
def test_ready(client) -> None:
    answer = client.get("/health/ready")
    assert answer.status_code == 200
    assert answer.json() == {
        "db": True,
        "worker_last_seen": None,
        "jobs_dead": 0,
        "oldest_due_job_s": 0,
    }


def test_not_ready_without_a_database(client, monkeypatch) -> None:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.api import health

    nowhere = create_engine("postgresql+psycopg2://nobody:x@127.0.0.1:1/none")
    monkeypatch.setattr(health, "SessionLocal", sessionmaker(nowhere))
    answer = client.get("/health/ready")
    assert answer.status_code == 503 and answer.json()["db"] is False


def test_errors_have_one_shape(client) -> None:
    missing = client.get(f"{API}/nothing/here")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "NOT_FOUND"
    wrong = client.get(f"{API}/geo/coverage", params={"lat": 95, "lng": 36})
    assert wrong.status_code == 422
    assert wrong.json()["error"]["code"] == "VALIDATION_ERROR"


def test_an_accident_reveals_nothing(monkeypatch) -> None:
    from app.api import reference

    def broken(*_: object) -> None:
        raise RuntimeError("password=hunter2 at 10.0.0.3")

    monkeypatch.setattr(reference, "coverage", broken)
    careful = TestClient(app, raise_server_exceptions=False)
    answer = careful.get(f"{API}/geo/coverage", params={"lat": 33.5, "lng": 36.3})
    assert answer.status_code == 500
    assert answer.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "hunter2" not in answer.text and "10.0.0.3" not in answer.text


def test_only_our_web_pages_may_call(client) -> None:
    def allowed(origin: str) -> str | None:
        headers = {"Origin": origin, "Access-Control-Request-Method": "POST"}
        answer = client.options(f"{API}/auth/login", headers=headers)
        found: str | None = answer.headers.get("access-control-allow-origin")
        return found

    assert allowed("http://localhost:5173") == "http://localhost:5173"
    assert allowed("https://evil.example") is None


def test_only_our_host_names(monkeypatch) -> None:
    monkeypatch.setattr(settings, "allowed_hosts", ["api.example.com"])
    guarded = TestClient(create_app(), base_url="http://evil.example")
    assert guarded.get(f"{API}/categories").status_code == 400
    # Probes call the container by its address.
    assert guarded.get("/health/live").status_code == 200
    right = TestClient(guarded.app, base_url="http://api.example.com")
    assert right.get(f"{API}/categories").status_code == 200


def test_documentation_is_not_shown_in_production(client, monkeypatch) -> None:
    assert client.get("/openapi.json").status_code == 200
    monkeypatch.setattr(settings, "app_env", "production")
    deployed = TestClient(create_app())
    assert deployed.get("/openapi.json").status_code == 404
    assert deployed.get("/docs").status_code == 404


def test_huge_bodies_are_refused(client) -> None:
    declared = client.post(f"{API}/auth/login", content=b"x" * 300_000)
    assert declared.status_code == 413
    assert declared.json()["error"]["code"] == "FILE_TOO_LARGE"

    undeclared = client.post(f"{API}/auth/login", content=(b"x" * 10_000 for _ in range(40)))
    assert undeclared.status_code == 413


def test_answers_are_compressed(client) -> None:
    with client.stream("GET", f"{API}/governorates", headers={"Accept-Encoding": "gzip"}) as answer:
        assert answer.headers["content-encoding"] == "gzip"
        raw = b"".join(answer.iter_raw())
    assert len(json.loads(gzip.decompress(raw))) == 14


# --- Section 4 ----------------------------------------------------------------
def test_config_tells_no_secret(client, monkeypatch) -> None:
    answer = client.get(f"{API}/config")
    body = answer.json()
    assert body["app"] == {"name_ar": "فرصة", "name_en": "Forsa", "min_version": "1.0.0"}
    assert body["features"] == {"push": False, "whatsapp": False, "email": False, "ai": False}
    assert body["map"]["provider"] == "openfreemap"
    assert body["map"]["tilejson_url"].startswith("https://tiles.openfreemap.org/")
    assert "OpenStreetMap" in body["map"]["attribution"]
    assert (body["supported_countries"], body["default_governorate"]) == (["SY"], "SY-DI")
    assert body["currency"]["code"] == "SYP"
    assert body["limits"]["min_discount_percent"] == 10
    for secret in (settings.jwt_secret_key, settings.proof_pepper, settings.qr_signing_key):
        assert secret not in answer.text


@pytest.mark.parametrize(
    ("provider", "changes", "tilejson"),
    [
        ("none", {}, None),
        (
            "maptiler",
            {"maptiler_api_key": "k1"},
            "https://api.maptiler.com/tiles/v3/tiles.json?key=k1",
        ),
        (
            "selfhosted",
            {
                "map_tilejson_url": "https://t.example/syria.json",
                "map_glyphs_url": "https://t.example/f",
            },
            "https://t.example/syria.json",
        ),
    ],
)
def test_map_providers(client, monkeypatch, provider, changes, tilejson) -> None:
    for name, value in {"map_provider": provider, **changes}.items():
        monkeypatch.setattr(settings, name, value)
    assert client.get(f"{API}/config").json()["map"]["tilejson_url"] == tilejson


@requires_db
def test_governorates_count_what_is_on_offer(world: World, client) -> None:
    active_counts.clear()
    before = {g["code"]: g for g in client.get(f"{API}/governorates").json()}
    assert len(before) == 14 and {g["active_count"] for g in before.values()} == {0}
    damascus = before["SY-DI"]
    west, south, east, north = damascus["bbox"]
    assert west < damascus["center"]["lng"] < east and south < damascus["center"]["lat"] < north
    assert damascus["name_ar"] == "دمشق"

    world.person("ليلى").share()
    active_counts.clear()
    after = {g["code"]: g["active_count"] for g in client.get(f"{API}/governorates").json()}
    assert after["SY-DI"] == 1 and sum(after.values()) == 1


def test_categories_are_food_in_both_languages(client) -> None:
    categories = client.get(f"{API}/categories").json()
    assert len({c["slug"] for c in categories}) == len(categories) >= 10
    assert all(c["name_ar"] and c["name_en"] for c in categories)
