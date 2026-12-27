"""
The settings of MediBot on its own (SEP-3). Every name starts with MEDIBOT_.

Both applications share one database, in which MediBot has a role of its own with few rights (SEP-4,
preventvital/data_access.py). Settings that are the same for both, those in SHARED, are also read
under PreventVital's name when MediBot's own is not set; the start then says which. Nothing else of PreventVital's settings is
read: no mail, no report files, no library, no model for answers.

Data keys: MEDIBOT_DATA_KEYS, the first one encrypts. Chats from before are encrypted with PreventVital's key; as long as that
key is given too, it is used for reading only. `flask --app medibot_app medibot rotate-encryption` ends the need for it.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

from preventvital import local_only
from preventvital.config import (
    BASE_DIR, CONFIGS, ENV_VAR, MEDIBOT, ConfigError, data_keys, default_file, equal_keys, key_problems, listed_keys,
    normalize_database_url, production_limits, read_secret_files, resolve_environment, server_problems, signing_key,
)

log = logging.getLogger("medibot")
SHARED = ("ALLOW_SQLITE", "CLINICAL_APPROVAL_MAX_AGE_DAYS", "DATABASE_URL", "DB_STATEMENT_TIMEOUT_MS", "EMERGENCY_MODEL_DIR",
          "SAFEKEEPING_DIR", "SERVICE_SUSPENDED", "TRUSTED_PROXY_COUNT")


def environment(env: str | None = None) -> str:
    return resolve_environment(env or os.environ.get("MEDIBOT_ENV") or os.environ.get(ENV_VAR))


def _read(name: str, borrowed: list[str]) -> str:
    own = os.environ.get("MEDIBOT_" + name, "").strip()
    if own or name not in SHARED:
        return own
    other = os.environ.get("PREVENTVITAL_" + name, "").strip()
    if other:
        borrowed.append("PREVENTVITAL_" + name)
    return other


def _number(cfg: dict, name: str, raw: str) -> None:
    if raw:
        try:
            cfg[name] = int(raw)
        except ValueError as exc:
            raise ConfigError(f"MEDIBOT_{name} must be an integer") from exc


def _data_keys(cfg: dict, borrowed: list[str]) -> list[str]:
    own, earlier = listed_keys("MEDIBOT_DATA_KEYS"), data_keys({})
    if earlier and not own:
        borrowed.append("the data keys of PreventVital")
    cfg["READ_KEYS"] = [k for k in earlier if k not in own] if own else []
    return own or earlier


def load_settings(env: str, db_path: str | None = None, overrides: dict | None = None) -> dict:
    cls, borrowed = CONFIGS[env], []        # type: ignore[var-annotated]
    read_secret_files()
    cfg = {k: getattr(cls, k) for k in dir(cls) if k.isupper()}
    cfg.update(APPLICATION=MEDIBOT, RATE_LIMITS=dict(cfg["RATE_LIMITS"]), MAIL_TRANSPORT="none", LAB_STORAGE_DIR=None,
               KNOWLEDGE_DIR=None, DEMO=os.environ.get("PREVENTVITAL_DEMO") == "1", AUDIT_KEY=None)
    url = _read("DATABASE_URL", borrowed) or os.environ.get("DATABASE_URL")
    cfg["DATABASE_URL"] = normalize_database_url(url or f"sqlite:///{db_path or default_file(MEDIBOT)}")
    cfg["DATA_KEYS"] = _data_keys(cfg, borrowed)
    cfg["METRICS_TOKEN"] = _read("METRICS_TOKEN", borrowed) or None
    for name in ("DB_STATEMENT_TIMEOUT_MS", "TRUSTED_PROXY_COUNT", "CLINICAL_APPROVAL_MAX_AGE_DAYS"):
        _number(cfg, name, _read(name, borrowed))
    cfg["ALLOW_SQLITE"] = cfg["ALLOW_SQLITE"] or _read("ALLOW_SQLITE", borrowed) == "1"
    cfg["EMERGENCY_MODEL_DIR"] = _read("EMERGENCY_MODEL_DIR", borrowed) or None
    # Anything that is not a clear "no" stops the service: a typing error must not leave it running.
    cfg["SERVICE_SUSPENDED"] = _read("SERVICE_SUSPENDED", borrowed).lower() not in ("", "0", "false", "no")
    # Deleted chats are written down outside the database, in the same list as today, so that a restore does not bring them back.
    folder = _read("SAFEKEEPING_DIR", borrowed) or os.environ.get("PREVENTVITAL_LAB_STORAGE_DIR")
    if not folder and env != "production":
        folder = str((Path(db_path).parent if db_path else BASE_DIR / "database") / "lab_files")
    cfg["SAFEKEEPING_DIR"] = folder or None
    if overrides:
        cfg["RATE_LIMITS"].update(overrides.get("RATE_LIMITS", {}))
        cfg.update({k: v for k, v in overrides.items() if k != "RATE_LIMITS"})
    production_limits(cfg)
    _validate(cfg)
    if borrowed:
        log.warning("MediBot uses settings of PreventVital: %s. Its own names start with MEDIBOT_.", ", ".join(sorted(borrowed)))
    return cfg


def _validate(cfg: dict) -> None:
    if not 1 <= int(cfg["CLINICAL_APPROVAL_MAX_AGE_DAYS"]) <= 365:
        raise ConfigError("MEDIBOT_CLINICAL_APPROVAL_MAX_AGE_DAYS must be between 1 and 365")
    if cfg["ENV_NAME"] != "production":
        if unsafe := local_only.serving_problems(cfg["ENV_NAME"], local_only.addresses_asked_for(), local_only.debug_asked_for(),
                                                 bool(cfg["DEMO"])):
            raise ConfigError("Unsafe development configuration: " + "; ".join(unsafe))
        return
    name, signing = signing_key(MEDIBOT)
    problems = key_problems(name, [signing] if signing else [], "session signing key")
    problems += key_problems("MEDIBOT_DATA_KEYS", cfg["DATA_KEYS"], "encryption key for chats")
    problems += equal_keys([(name, signing), ("PREVENTVITAL_SECRET_KEY", os.environ.get("PREVENTVITAL_SECRET_KEY", "")),
                            *(("MEDIBOT_DATA_KEYS", k) for k in cfg["DATA_KEYS"])])
    if cfg["DEMO"]:
        problems.append("PREVENTVITAL_DEMO is for the local research demonstration only")
    if not cfg["SAFEKEEPING_DIR"]:
        problems.append("MEDIBOT_SAFEKEEPING_DIR must be set: deletions are recorded there, so that a restored backup does "
                        "not bring deleted chats back. With one database it is the directory that PreventVital uses")
    problems += server_problems(cfg)
    if problems:
        raise ConfigError("Unsafe production configuration: " + "; ".join(problems))
