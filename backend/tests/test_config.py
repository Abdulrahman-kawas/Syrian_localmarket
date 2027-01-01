"""Settings: every key is documented, and an unsafe server does not start (acceptance
item 14)."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from app import keys
from app.core import config
from app.core.config import ConfigurationError, Settings, check_settings

BACKEND = Path(__file__).resolve().parents[1]
EXAMPLE = BACKEND.parent / ".env.example"
FRESH = keys.generate()
GOOD = {
    "app_env": "production",
    "jwt_secret_key": FRESH["JWT_SECRET_KEY"],
    "proof_pepper": FRESH["PROOF_PEPPER"],
    "qr_signing_key": FRESH["QR_SIGNING_KEY"],
    "database_url": "postgresql://market:a-long-and-private-one@db.internal:5432/market",
    "allowed_hosts": "api.example.com",
    "cors_origins": "https://admin.example.com",
    "rate_limit_enabled": "true",
    "email_provider": "smtp",
    "smtp_host": "mail.example.com",
    "email_from": "codes@example.com",
}


@pytest.fixture(autouse=True)
def _nothing_from_outside(monkeypatch):
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)


def _refusal(**changes: str) -> str:
    with pytest.raises(ConfigurationError) as refused:
        check_settings(Settings(**(GOOD | changes)))  # type: ignore[arg-type]
    return str(refused.value)


def test_a_complete_production_server_starts() -> None:
    ready = check_settings(Settings(**GOOD))  # type: ignore[arg-type]
    assert ready.database_url.startswith("postgresql+psycopg2://")
    assert ready.proxy_hops == 1


@pytest.mark.parametrize("name", ["jwt_secret_key", "proof_pepper", "qr_signing_key"])
@pytest.mark.parametrize("app_env", ["staging", "production"])
def test_a_missing_secret_is_named(name: str, app_env: str) -> None:
    assert name.upper() in _refusal(app_env=app_env, **{name: ""})


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"jwt_secret_key": "change-me-in-production"}, "JWT_SECRET_KEY"),
        ({"proof_pepper": "z" * 64}, "PROOF_PEPPER"),
        ({"qr_signing_key": FRESH["QR_SIGNING_KEY"][:40]}, "QR_SIGNING_KEY"),
        ({"qr_signing_key": FRESH["PROOF_PEPPER"]}, "must all differ"),
        ({"app_debug": "true"}, "APP_DEBUG"),
        ({"allowed_hosts": "*"}, "ALLOWED_HOSTS"),
        ({"allowed_hosts": "*.example.com"}, "ALLOWED_HOSTS"),
        ({"cors_origins": "*"}, "CORS_ORIGINS"),
        ({"cors_origins": "https://a.example.com,http://localhost:5173"}, "CORS_ORIGINS"),
        ({"database_url": "postgresql://localmarket:localmarket@db/market"}, "DATABASE_URL"),
        ({"database_url": "postgresql://market@db/market"}, "DATABASE_URL"),
        ({"rate_limit_enabled": "false"}, "RATE_LIMIT_ENABLED"),
        ({"email_provider": "none"}, "EMAIL_PROVIDER"),
        ({"smtp_host": ""}, "SMTP_HOST is required by EMAIL_PROVIDER=smtp"),
        ({"storage_provider": "s3"}, "S3_BUCKET is required by STORAGE_PROVIDER=s3"),
        ({"ai_provider": "gemini"}, "AI_PROVIDER='gemini' has no adapter"),
        ({"ai_provider": "anthropic"}, "ANTHROPIC_API_KEY is required by AI_PROVIDER=anthropic"),
        ({"ai_provider": "openai", "openai_api_key": "k"}, "AI_MODEL is required by AI_PROVIDER"),
        ({"map_provider": "google"}, "MAP_PROVIDER='google' has no adapter"),
    ],
)
def test_unsafe_settings_are_named(changes: dict[str, str], expected: str) -> None:
    assert expected in _refusal(**changes)


@pytest.mark.parametrize("public", sorted(config._PUBLIC_KEYS))
def test_keys_printed_in_the_contract_are_refused(public: str) -> None:
    assert "PROOF_PEPPER is a public example value" in _refusal(proof_pepper=public)


def test_a_refusal_names_keys_and_never_shows_values() -> None:
    message = _refusal(jwt_secret_key="short-but-secret", app_debug="true")
    assert "short-but-secret" not in message
    assert "a-long-and-private-one" not in message
    shown = repr(Settings(**GOOD))  # type: ignore[arg-type]
    assert FRESH["PROOF_PEPPER"] not in shown and "a-long-and-private-one" not in shown


def test_development_makes_its_own_secrets_once(tmp_path) -> None:
    file = tmp_path / "keys" / "local"
    first = check_settings(Settings(app_env="development", local_keys_file=str(file)))
    again = check_settings(Settings(app_env="development", local_keys_file=str(file)))
    assert first.proof_pepper == again.proof_pepper
    assert file.stat().st_mode & 0o077 == 0
    assert "PROOF_PEPPER" in file.read_text()


def test_given_secrets_need_no_file(tmp_path) -> None:
    """A trial host wipes its disk at every restart, so nothing may live only there."""
    file = tmp_path / "keys" / "local"
    given = Settings(
        app_env="development",
        local_keys_file=str(file),
        jwt_secret_key=FRESH["JWT_SECRET_KEY"],
        proof_pepper=FRESH["PROOF_PEPPER"],
        qr_signing_key=FRESH["QR_SIGNING_KEY"],
    )
    assert check_settings(given).proof_pepper == FRESH["PROOF_PEPPER"]
    assert not file.parent.exists()


# --- .env.example -------------------------------------------------------------
def _example() -> tuple[dict[str, str], set[str]]:
    """The keys that work, and those with only a place (commented out)."""
    lines = EXAMPLE.read_text(encoding="utf-8").splitlines()
    active = dict(line.split("=", 1) for line in lines if re.match(r"[A-Z0-9_]+=", line))
    planned = {m[1] for line in lines if (m := re.match(r"# ([A-Z0-9_]+)=", line))}
    return active, planned


def test_every_setting_is_documented_with_its_default() -> None:
    active, planned = _example()
    assert set(active) == {name.upper() for name in Settings.model_fields}
    assert not planned & set(active)
    written = Settings(_env_file=EXAMPLE)  # type: ignore[call-arg]
    assert written.model_dump() == Settings().model_dump()


def test_places_kept_for_later() -> None:
    _, planned = _example()
    assert planned >= {
        "GEMINI_API_KEY",
        "AZURE_OPENAI_API_KEY",
        "OLLAMA_URL",
        "GOOGLE_MAPS_API_KEY",
        "NOMINATIM_URL",
        "OSRM_URL",
        "OPENROUTESERVICE_API_KEY",
        "RESEND_API_KEY",
        "WHATSAPP_ACCESS_TOKEN",
        "FCM_SERVICE_ACCOUNT_JSON",
        "APNS_PRIVATE_KEY",
        "SENTRY_DSN",
        "APPLICATIONINSIGHTS_CONNECTION_STRING",
    }


# --- Real processes -----------------------------------------------------------
_PROGRAMS = {
    "api": ["-m", "uvicorn", "app.main:app", "--port", "0"],
    "worker": ["-m", "app.worker"],
    "migrations": ["-m", "alembic", "upgrade", "head"],
}


def _start(
    folder: Path, program: str, changes: dict[str, str | None]
) -> subprocess.CompletedProcess[str]:
    env = {"PATH": os.environ["PATH"], "PYTHONDONTWRITEBYTECODE": "1"}
    env |= {name.upper(): value for name, value in GOOD.items()}
    env |= {name: value for name, value in changes.items() if value is not None}
    env = {name: value for name, value in env.items() if name not in changes or changes[name]}
    return subprocess.run(
        [sys.executable, *_PROGRAMS[program]],
        cwd=folder,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def test_real_processes_stop_at_once(tmp_path) -> None:
    # A copy, so that nobody's own .env fills the gaps.
    folder = tmp_path / "backend"
    skip = shutil.ignore_patterns("__pycache__")
    shutil.copytree(BACKEND / "app", folder / "app", ignore=skip)
    shutil.copytree(BACKEND / "alembic", folder / "alembic", ignore=skip)
    shutil.copy(BACKEND / "alembic.ini", folder)
    cases: list[tuple[str, dict[str, str | None], str]] = [
        ("api", {"JWT_SECRET_KEY": None}, "JWT_SECRET_KEY"),
        ("api", {"PROOF_PEPPER": "0" * 64, "QR_SIGNING_KEY": "0" * 64}, "must all differ"),
        ("api", {"DATABASE_URL": config._DEV_DATABASE_URL}, "DATABASE_URL"),
        ("worker", {"PROOF_PEPPER": None}, "PROOF_PEPPER"),
        ("worker", {"QR_SIGNING_KEY": next(iter(config._PUBLIC_KEYS))}, "QR_SIGNING_KEY"),
        ("migrations", {"JWT_SECRET_KEY": "secret"}, "JWT_SECRET_KEY"),
    ]
    with ThreadPoolExecutor(4) as pool:
        ended = list(pool.map(lambda case: _start(folder, case[0], case[1]), cases))
    for (program, _, name), result in zip(cases, ended, strict=True):
        output = result.stdout + result.stderr
        assert result.returncode != 0, (program, name, output)
        assert "Refusing to start in 'production'" in output and name in output
        assert "a-long-and-private-one" not in output
