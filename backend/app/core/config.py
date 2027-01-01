"""Application configuration, read from the environment (or a local ``.env``).

Every key is documented in ``.env.example``; ``tests/test_config.py`` keeps the two in
step. In staging and production the process refuses to start while any setting is
missing, a development or test value, or dangerously open, and says which ones. It names
keys only and never prints a value.
"""

from __future__ import annotations

import os
import re
from functools import cached_property, lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from app.core.local_keys import load_or_create

_REPO_ROOT = Path(__file__).resolve().parents[3]
# Tests must not depend on whatever happens to be in somebody's .env.
_ENV_FILES = () if os.environ.get("APP_ENV") == "test" else (_REPO_ROOT / ".env", ".env")

_DEV_DATABASE_URL = "postgresql+psycopg2://localmarket:localmarket@localhost:5432/localmarket"
_WEAK_DB_PASSWORDS = frozenset({"", "localmarket", "postgres", "password", "admin", "changeme"})
_LOCAL_HOSTS = ("localhost", "127.0.0.1", "[::1]", "0.0.0.0", "10.0.2.2")
_HEX_KEY = re.compile(r"^[0-9a-f]{64}$")
# Printed in docs/CONTRACT.md section 9, so known to the whole world.
_PUBLIC_KEYS = frozenset(
    {
        "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f",
        "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
        "ffeeddccbbaa99887766554433221100ffeeddccbbaa99887766554433221100",
        "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
    }
)
_ENV_ALIASES = {"dev": "development", "stage": "staging", "prod": "production"}

# Adapters that ship in this version; every other name in .env.example is a reserved place.
_ADAPTERS = {
    "map": ("openfreemap", "selfhosted", "maptiler", "none"),
    "storage": ("local", "database", "s3", "azure"),
    "email": ("none", "smtp", "acs"),
    "whatsapp": ("none", "acs"),
    "push": ("none", "expo", "azure_nh"),
    "ai": ("none", "anthropic", "openai"),
    "geocoder": ("builtin",),
    "routing": ("none",),
}
_ADAPTER_KEYS: dict[tuple[str, str], tuple[str, ...]] = {
    ("map", "selfhosted"): ("map_tilejson_url", "map_glyphs_url"),
    ("map", "maptiler"): ("maptiler_api_key",),
    ("storage", "s3"): (
        "s3_endpoint",
        "s3_bucket",
        "s3_access_key",
        "s3_secret_key",
        "media_public_base_url",
    ),
    ("storage", "azure"): ("azure_storage_connection_string",),
    ("email", "smtp"): ("smtp_host", "email_from"),
    ("email", "acs"): ("acs_connection_string", "email_from"),
    ("whatsapp", "acs"): (
        "acs_connection_string",
        "acs_whatsapp_channel_id",
        "acs_whatsapp_template",
    ),
    ("push", "azure_nh"): (
        "azure_notification_hubs_connection_string",
        "azure_notification_hubs_hub_name",
    ),
    ("ai", "anthropic"): ("ai_model", "anthropic_api_key"),
    ("ai", "openai"): ("ai_model", "openai_api_key", "openai_base_url"),
}

StrList = Annotated[list[str], NoDecode]


class ConfigurationError(RuntimeError):
    """The environment is not safe to run with."""


def _secret(default: str = "") -> str:
    """A string field that never appears in ``repr(settings)``."""
    field: str = Field(default=default, repr=False)
    return field


class Settings(BaseSettings):
    """Central settings object."""

    model_config = SettingsConfigDict(
        env_file=_ENV_FILES,
        env_file_encoding="utf-8",
        env_ignore_empty=True,  # `KEY=` in .env means "not set"
        extra="ignore",
        case_sensitive=False,
        hide_input_in_errors=True,
    )

    # --- Application ---------------------------------------------------------
    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_debug: bool = False
    app_name_ar: str = "لمّة"
    app_name_en: str = "Lamma"
    min_app_version: str = "1.0.0"
    api_prefix: str = "/api/v1"
    # Where the website is, for the links on invoices and the button in the sign-in
    # e-mail. Empty: invoices point at this server, and the e-mail has only the code.
    site_url: str = ""
    allowed_hosts: StrList = Field(default_factory=lambda: ["*"])
    cors_origins: StrList = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://localhost:8081",
            "http://localhost:19006",
        ]
    )
    # How many of OUR proxies sit in front of the API. None: 1 when deployed, else 0.
    trusted_proxy_hops: int | None = Field(default=None, ge=0, le=5)
    supported_countries: StrList = Field(default_factory=lambda: ["SY"])

    # --- Database ------------------------------------------------------------
    database_url: str = _secret(_DEV_DATABASE_URL)
    migration_database_url: str = _secret()
    db_pool_size: int = Field(default=10, ge=1)
    db_max_overflow: int = Field(default=10, ge=0)
    db_statement_timeout_ms: int = Field(default=15_000, ge=0)
    db_pgbouncer: bool = False
    redis_url: str = _secret()

    # --- Secrets (python -m app.keys) ----------------------------------------
    jwt_secret_key: str = _secret()
    proof_pepper: str = _secret()
    qr_signing_key: str = _secret()
    qr_signing_kid: int = Field(default=1, ge=1, le=255)
    local_keys_file: str = str(_REPO_ROOT / ".env.local-keys")

    # --- Rules an operator may tune ------------------------------------------
    free_cooldown_hours: float = Field(default=20, ge=0)
    free_cooldown_waiver_minutes: int = Field(default=30, ge=0)
    # Days to keep phone and e-mail in finished custody records. None = keep.
    custody_contact_days: int | None = Field(default=None, ge=1)
    # Days a new business may sell before an administrator has checked it. 0 = not at all,
    # -1 = for ever.
    business_verify_grace_days: int = Field(default=30, ge=-1, le=3650)
    rate_limit_enabled: bool = True
    # Pages with a live line that one process may hold. 0: no lines, pages ask now and then.
    live_connections: int = Field(default=5_000, ge=0, le=60_000)

    # --- Getting in ----------------------------------------------------------
    # OAuth client ids of the website and the apps. The first is the website's.
    google_client_ids: StrList = Field(default_factory=list)
    # Who may use a password: administrators only, or everybody (example accounts).
    password_sign_in: Literal["admins", "all"] = "admins"
    # Only for python -m app.db.demo, which production refuses.
    seed_admin_password: str = _secret()

    # --- Images --------------------------------------------------------------
    max_upload_size_mb: int = Field(default=10, ge=1)
    max_image_megapixels: int = Field(default=24, ge=1)
    image_workers: int = Field(default=2, ge=1)

    # --- Storage -------------------------------------------------------------
    storage_provider: str = "local"
    media_public_base_url: str = ""
    local_media_root: str = "media_store"
    s3_endpoint: str = ""
    s3_region: str = "auto"
    s3_bucket: str = ""
    s3_access_key: str = _secret()
    s3_secret_key: str = _secret()
    azure_storage_connection_string: str = _secret()
    azure_storage_container: str = "media"

    # --- Email ---------------------------------------------------------------
    email_provider: str = "none"
    email_from: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = _secret()
    smtp_security: Literal["starttls", "tls", "none"] = "starttls"
    acs_connection_string: str = _secret()

    # --- WhatsApp ------------------------------------------------------------
    whatsapp_provider: str = "none"
    acs_whatsapp_channel_id: str = ""
    acs_whatsapp_template: str = ""
    acs_whatsapp_template_language: str = "ar"

    # --- Push ----------------------------------------------------------------
    push_provider: str = "none"
    expo_access_token: str = _secret()
    azure_notification_hubs_connection_string: str = _secret()
    azure_notification_hubs_hub_name: str = ""

    # --- Map -----------------------------------------------------------------
    map_provider: str = "openfreemap"
    map_tilejson_url: str = ""
    map_glyphs_url: str = ""
    maptiler_api_key: str = _secret()

    # --- Artificial intelligence: drafts the words of an offer from its picture ----
    ai_provider: str = "none"
    ai_model: str = ""
    ai_timeout_seconds: float = Field(default=20, gt=0, le=60)
    # Every picture and every question costs the operator a little: counted over 24 hours,
    # pictures and questions apart.
    ai_daily_limit_per_user: int = Field(default=20, ge=1)
    ai_daily_limit_total: int = Field(default=500, ge=1)
    anthropic_api_key: str = _secret()
    openai_api_key: str = _secret()
    openai_base_url: str = "https://api.openai.com/v1"

    # --- Shipping companies (contract, section 31) ----------------------------
    # Off: the choice is shown and locked. The companies are kept in the admin pages.
    shipping: bool = False

    # --- Reserved for later versions -----------------------------------------
    geocoder_provider: str = "builtin"
    routing_provider: str = "none"

    @field_validator(
        "cors_origins", "allowed_hosts", "supported_countries", "google_client_ids", mode="before"
    )
    @classmethod
    def _split_list(cls, value: object) -> object:
        """Accept ``a,b`` as well as a JSON list."""
        if not isinstance(value, str):
            return value
        text = value.strip()
        if text.startswith("[") and text.endswith("]"):
            text = text[1:-1]
        return [item.strip().strip("\"'") for item in text.split(",") if item.strip().strip("\"'")]

    @field_validator("app_env", mode="before")
    @classmethod
    def _canonical_env(cls, value: object) -> object:
        if isinstance(value, str):
            name = value.strip().lower()
            return _ENV_ALIASES.get(name, name)
        return value

    @field_validator("database_url", "migration_database_url")
    @classmethod
    def _explicit_driver(cls, value: str) -> str:
        """Hosts hand out ``postgres://`` URLs; this project ships psycopg2 only."""
        for scheme in ("postgres://", "postgresql://"):
            if value.startswith(scheme):
                return "postgresql+psycopg2://" + value.removeprefix(scheme)
        return value

    @cached_property
    def proof_pepper_bytes(self) -> bytes:
        return bytes.fromhex(self.proof_pepper)

    @cached_property
    def qr_signing_key_bytes(self) -> bytes:
        return bytes.fromhex(self.qr_signing_key)

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def proxy_hops(self) -> int:
        if self.trusted_proxy_hops is None:
            return 1 if self.is_deployed else 0
        return self.trusted_proxy_hops

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_deployed(self) -> bool:
        """Reachable by strangers, so the strict checks apply."""
        return self.app_env in {"staging", "production"}

    # --- Start-up checks -----------------------------------------------------
    def provider_problems(self) -> list[str]:
        """Unknown or planned adapters, and keys a chosen adapter lacks (any environment)."""
        problems: list[str] = []
        for capability, shipped in _ADAPTERS.items():
            chosen = getattr(self, f"{capability}_provider")
            name = f"{capability.upper()}_PROVIDER"
            if chosen not in shipped:
                problems.append(
                    f"{name}={chosen!r} has no adapter in this version, use one of: "
                    + ", ".join(shipped)
                )
            for key in _ADAPTER_KEYS.get((capability, chosen), ()):
                if not getattr(self, key):
                    problems.append(f"{key.upper()} is required by {name}={chosen}")
        return problems

    def key_problems(self) -> list[str]:
        """Secrets that are missing or malformed (any environment)."""
        problems = []
        if len(self.jwt_secret_key) < 32:
            problems.append("JWT_SECRET_KEY must have 32 or more characters")
        for name in ("proof_pepper", "qr_signing_key"):
            if not _HEX_KEY.match(getattr(self, name)):
                problems.append(f"{name.upper()} must be 64 lower-case hexadecimal characters")
        return problems

    def deployment_problems(self) -> list[str]:
        """Everything else that makes these settings unsafe for a public server."""
        problems: list[str] = []
        secrets = {
            "JWT_SECRET_KEY": self.jwt_secret_key,
            "PROOF_PEPPER": self.proof_pepper,
            "QR_SIGNING_KEY": self.qr_signing_key,
        }
        problems += [
            f"{name} is a public example value" for name, v in secrets.items() if v in _PUBLIC_KEYS
        ]
        if len(set(secrets.values())) != len(secrets):
            problems.append("JWT_SECRET_KEY, PROOF_PEPPER and QR_SIGNING_KEY must all differ")
        if self.app_debug:
            problems.append("APP_DEBUG must be false")
        if not self.allowed_hosts or any("*" in host for host in self.allowed_hosts):
            problems.append("ALLOWED_HOSTS must list the exact host names of this API")
        if not self.cors_origins or any(
            "*" in origin or any(host in origin for host in _LOCAL_HOSTS)
            for origin in self.cors_origins
        ):
            problems.append("CORS_ORIGINS must list real web origins, not '*' or localhost")
        problems += self._database_problems()
        if not self.rate_limit_enabled:
            problems.append("RATE_LIMIT_ENABLED must be true")
        if self.email_provider == "none" and not self.google_client_ids:
            problems.append("EMAIL_PROVIDER or GOOGLE_CLIENT_IDS is needed for people to get in")
        return problems

    def _database_problems(self) -> list[str]:
        try:
            url = make_url(self.database_url)
        except ArgumentError:
            return ["DATABASE_URL is not a valid database URL"]
        if (url.password or "").lower() in _WEAK_DB_PASSWORDS:
            return ["DATABASE_URL is missing or uses a well-known default password"]
        return []


def check_settings(candidate: Settings) -> Settings:
    """Return the settings, or refuse to run with them."""
    if candidate.app_env == "development":
        local = None
        for name in ("jwt_secret_key", "proof_pepper", "qr_signing_key"):
            if not getattr(candidate, name):
                local = local or load_or_create(Path(candidate.local_keys_file))
                setattr(candidate, name, local.get(name.upper(), ""))
    problems = candidate.key_problems() + candidate.provider_problems()
    if candidate.is_deployed:
        problems += candidate.deployment_problems()
    if problems:
        listing = "\n".join(f"  - {problem}" for problem in problems)
        raise ConfigurationError(
            f"Refusing to start in '{candidate.app_env}':\n{listing}\n"
            "See .env.example. `python -m app.keys` prints fresh secrets."
        )
    return candidate


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton."""
    return check_settings(Settings())


settings = get_settings()
