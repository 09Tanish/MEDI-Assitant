"""
Environment-based configuration for the PreventVital foundation.

Select a configuration with PREVENTVITAL_ENV = development | testing | production
(default: development). Secrets are only ever read from environment variables
in production; development may fall back to locally generated, git-ignored key
files so the app still runs with zero setup, as MediBot always has.
"""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_VAR = "PREVENTVITAL_ENV"


class ConfigError(RuntimeError):
    """Raised when required production configuration is missing or unsafe."""


class BaseConfig:
    ENV_NAME = "base"
    TESTING = False

    # Database. DATABASE_URL (Render/Heroku convention) or PREVENTVITAL_DATABASE_URL.
    DATABASE_URL: str | None = None
    AUTO_MIGRATE = False            # apply Alembic migrations at start-up
    ALLOW_SQLITE = True

    # Auth sessions (server-side, revocable). Security defaults, not clinical values.
    SESSION_IDLE_TIMEOUT_SECONDS = 30 * 60
    SESSION_ABSOLUTE_TIMEOUT_SECONDS = 12 * 60 * 60
    PASSWORD_RESET_TTL_SECONDS = 30 * 60
    PASSWORD_MIN_LENGTH = 12
    PASSWORD_MAX_LENGTH = 128

    # Argon2id parameters (argon2-cffi defaults = RFC 9106 low-memory profile).
    ARGON2_TIME_COST = 3
    ARGON2_MEMORY_COST = 65536      # KiB
    ARGON2_PARALLELISM = 4

    # Rate limits: name -> (max attempts, window seconds). In-memory, per process.
    RATE_LIMITS = {
        "login_account": (10, 15 * 60),
        "login_ip": (50, 15 * 60),
        "register_ip": (10, 60 * 60),
        "reset_request": (5, 60 * 60),
        "reset_confirm_ip": (20, 60 * 60),
        "reauth_account": (10, 15 * 60),
        "lab_upload": (20, 60 * 60),
    }

    # Account deletion grace period. 0 = erase immediately. [LEGAL] decision.
    DELETION_GRACE_SECONDS = 0

    # HTTPS / proxies
    FORCE_HTTPS = False
    HSTS_SECONDS = 0
    TRUSTED_PROXY_COUNT = 0

    # Laboratory reports (PR 2). Engineering limits, not clinical values.
    LAB_STORAGE_DIR: str | None = None          # encrypted report files; None = labs disabled (production)
    LAB_MAX_UPLOAD_BYTES = 20 * 1024 * 1024
    LAB_MAX_PDF_PAGES = 20
    LAB_MAX_IMAGE_PIXELS = 40_000_000           # decompression-bomb guard for images and rendered pages
    LAB_MIN_IMAGE_SIDE = 200
    LAB_OCR_DPI = 300
    LAB_OCR_TIMEOUT_SECONDS = 60
    LAB_LOW_CONFIDENCE = 0.80                   # extraction confidence below this needs attention
    LAB_MAX_REPORTS_PER_USER = 500
    LAB_PROCESS_INLINE = True                   # extract during the upload request

    # Mail transport for password-reset messages: none | console | memory | smtp
    MAIL_TRANSPORT = "none"
    PUBLIC_BASE_URL = "http://127.0.0.1:5000"


class DevelopmentConfig(BaseConfig):
    ENV_NAME = "development"
    AUTO_MIGRATE = True
    MAIL_TRANSPORT = "console"


class TestingConfig(BaseConfig):
    ENV_NAME = "testing"
    TESTING = True
    AUTO_MIGRATE = True
    MAIL_TRANSPORT = "memory"
    # Cheap hashing so the suite stays fast. Never use these values in production.
    ARGON2_TIME_COST = 1
    ARGON2_MEMORY_COST = 1024
    ARGON2_PARALLELISM = 1


class ProductionConfig(BaseConfig):
    ENV_NAME = "production"
    AUTO_MIGRATE = False            # run `flask --app app preventvital migrate` explicitly
    ALLOW_SQLITE = False
    FORCE_HTTPS = True
    HSTS_SECONDS = 31536000
    TRUSTED_PROXY_COUNT = 1         # Render / most PaaS terminate TLS at one proxy
    MAIL_TRANSPORT = "none"


CONFIGS = {c.ENV_NAME: c for c in (DevelopmentConfig, TestingConfig, ProductionConfig)}


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw in (None, ""):
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer") from exc


def normalize_database_url(url: str) -> str:
    """Use the psycopg 3 driver for PostgreSQL URLs (postgres:// is a legacy alias)."""
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def load_config(env_name: str | None = None, db_path: str | None = None,
                overrides: dict | None = None) -> dict:
    """Build the PreventVital settings dict for the chosen environment.

    `db_path` is the legacy MediBot SQLite path passed to create_app(); when no
    DATABASE_URL is configured the foundation tables live in that same file, so
    existing tests and local installs keep a single database.
    """
    env_name = (env_name or os.environ.get(ENV_VAR) or "development").strip().lower()
    if env_name not in CONFIGS:
        raise ConfigError(f"{ENV_VAR} must be one of {sorted(CONFIGS)}, not '{env_name}'")
    cls = CONFIGS[env_name]
    cfg = {k: getattr(cls, k) for k in dir(cls) if k.isupper()}
    cfg["RATE_LIMITS"] = dict(cfg["RATE_LIMITS"])

    url = os.environ.get("PREVENTVITAL_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not url:
        path = Path(db_path) if db_path else BASE_DIR / "database" / "medibot.db"
        url = f"sqlite:///{path}"
    cfg["DATABASE_URL"] = normalize_database_url(url)
    cfg["DATA_KEYS"] = [k.strip() for k in os.environ.get("PREVENTVITAL_DATA_KEYS", "").split(",") if k.strip()]
    cfg["MAIL_TRANSPORT"] = os.environ.get("PREVENTVITAL_MAIL_TRANSPORT", cfg["MAIL_TRANSPORT"])
    cfg["PUBLIC_BASE_URL"] = os.environ.get("PREVENTVITAL_PUBLIC_BASE_URL", cfg["PUBLIC_BASE_URL"]).rstrip("/")
    cfg["TRUSTED_PROXY_COUNT"] = _env_int("PREVENTVITAL_TRUSTED_PROXY_COUNT", cfg["TRUSTED_PROXY_COUNT"])
    cfg["DELETION_GRACE_SECONDS"] = _env_int("PREVENTVITAL_DELETION_GRACE_SECONDS", cfg["DELETION_GRACE_SECONDS"])
    if os.environ.get("PREVENTVITAL_ALLOW_SQLITE") == "1":
        cfg["ALLOW_SQLITE"] = True
    lab_dir = os.environ.get("PREVENTVITAL_LAB_STORAGE_DIR")
    if lab_dir:
        cfg["LAB_STORAGE_DIR"] = lab_dir
    elif cfg["ENV_NAME"] != "production":
        # Development/testing: next to the database file (git-ignored). Production must opt in explicitly.
        base = Path(db_path).parent if db_path else BASE_DIR / "database"
        cfg["LAB_STORAGE_DIR"] = str(base / "lab_files")
    if overrides:
        overrides = dict(overrides)
        if "RATE_LIMITS" in overrides:  # merge, so tests can override one limit
            cfg["RATE_LIMITS"].update(overrides.pop("RATE_LIMITS"))
        cfg.update(overrides)
    validate_config(cfg)
    return cfg


def validate_config(cfg: dict) -> None:
    if cfg["ENV_NAME"] != "production":
        return
    problems = []
    if not os.environ.get("MEDIBOT_SECRET_KEY"):
        problems.append("MEDIBOT_SECRET_KEY must be set (session signing key)")
    if not cfg["DATA_KEYS"]:
        problems.append("PREVENTVITAL_DATA_KEYS must be set (encryption key for health data)")
    if cfg["DATABASE_URL"].startswith("sqlite") and not cfg["ALLOW_SQLITE"]:
        problems.append("DATABASE_URL must point to PostgreSQL in production "
                        "(set PREVENTVITAL_ALLOW_SQLITE=1 only for a single-machine trial)")
    if problems:
        raise ConfigError("Unsafe production configuration: " + "; ".join(problems))
