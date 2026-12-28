"""
Operations support (Phase 13): readiness checks, safe failure responses and structured, non-sensitive logs.

* GET /api/health stays the liveness check (process is up; used by the platform's health check).
* GET /api/ready reports whether this instance can serve patients: database reachable and at the expected
  migration, encryption keys present, encrypted report storage present, writable, persistent (marker) and with
  free space. The answer never contains paths, hostnames, keys, user data or exception text.
* Database and storage failures inside /api/v1 become a JSON 503 with a stable code instead of a stack trace.
* PREVENTVITAL_LOG_FORMAT=json writes one JSON object per line. Access-log lines contain the method, the matched
  route pattern (not the concrete URL), status, duration and request id: never query strings, bodies, emails or IDs.
"""
from __future__ import annotations

import json
import logging
import os
import time
from functools import lru_cache

from flask import Flask, g, jsonify, request
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import SQLAlchemyError

from . import version
from .config import MEDIBOT

log = logging.getLogger("preventvital.ops")
access_log = logging.getLogger("preventvital.access")


@lru_cache(maxsize=1)
def head_revision() -> str:
    from alembic.script import ScriptDirectory

    from .migrate import alembic_config
    return ScriptDirectory.from_config(alembic_config("sqlite://")).get_current_head()


def _database_check(ext) -> dict:
    try:
        with ext.db.engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar() if inspect(conn).has_table(
                "alembic_version") else None
    except SQLAlchemyError:
        return {"status": "error", "code": "database_unreachable"}
    expected = head_revision()
    if rev != expected:
        return {"status": "error", "code": "migrations_pending"}
    return {"status": "ok", "revision": rev}


def _storage_check(ext) -> dict:
    cfg = ext.cfg
    from .core.filestore import open_store
    store = open_store(cfg, ext.db)
    if store is None:
        return {"status": "disabled", "detail": "report uploads are switched off on this server"}
    from .labs.models import LabReport
    try:
        with ext.db.engine.connect() as conn:
            stored = conn.scalar(select(func.count()).select_from(LabReport).where(LabReport.storage_key.is_not(None)))
            sample = list(conn.scalars(select(LabReport.storage_key).where(LabReport.storage_key.is_not(None))
                                       .order_by(LabReport.created_at.desc()).limit(20)))
    except SQLAlchemyError:
        return {"status": "unknown", "code": "database_unreachable"}
    try:
        out = store.health(expected_files=stored, sample_keys=sample)
    except OSError:
        return {"status": "error", "code": "storage_unreadable"}
    if out.get("status") == "ok" and sample and store.exists(sample[0]):
        # The configured data keys must open what is stored (wrong or lost key after a restore = not ready).
        try:
            store.get(sample[0])
        except Exception:  # noqa: BLE001 - any failure to decrypt is reported by code only
            return {"status": "error", "code": "data_key_mismatch"}
    out.pop("free_mib", None)   # public endpoint: status codes only, no capacity or counts
    out.pop("sampled", None)
    return out


def _keys_check(ext) -> dict:
    if ext.cfg["ENV_NAME"] == "production" and not ext.cfg.get("DATA_KEYS"):
        return {"status": "error", "code": "data_keys_missing"}   # validate_config already refuses this
    from .core.crypto import get_keyring
    try:
        get_keyring().decrypt(get_keyring().encrypt("readiness"))
    except Exception:  # noqa: BLE001 - any failure means encryption is unusable
        return {"status": "error", "code": "encryption_unavailable"}
    return {"status": "ok"}


DEMO_NOTICE = "Research demonstration: every person, report and value shown here is invented. Nothing is clinically approved."
EMERGENCY_REDUCED = ("Emergency recognition is reduced on this server: the emergency model is missing or cannot run, so only "
                     "known phrases are recognised. For research with synthetic data only. In an emergency call 112.")


def emergency_layer_works(app: Flask) -> bool:
    """Loads the model on the first call. The pages show EMERGENCY_REDUCED when this is false (PO-02)."""
    layer = app.extensions["medical_safety"].semantic_emergency
    return layer is not None and layer.ready()


def _emergency_check(app: Flask) -> dict:
    """AUD-00-007: production may not serve chats without every emergency layer."""
    if emergency_layer_works(app):
        return {"status": "ok"}
    if app.extensions["preventvital"].cfg["ENV_NAME"] == "production":
        return {"status": "error", "code": "emergency_model_unavailable"}
    return {"status": "disabled", "detail": "phrase patterns only: the emergency model is not installed or cannot run"}


def _recovery_check(app: Flask) -> dict:
    """Phase 17: a restored database is not ready before its recovery is finished."""
    from .core import recovery
    try:
        with app.extensions["preventvital"].db.session_factory() as s:
            return {"status": "error", "code": recovery.CODE} if recovery.locked(app, s) else {"status": "ok"}
    except SQLAlchemyError:
        return {"status": "error", "code": "recovery_state_unknown"}


def _access_check(app: Flask) -> dict:
    """SEP-4: MediBot alone has exactly the rights that it needs. Only in production, where it has a role of its own."""
    from . import data_access
    try:
        found = data_access.own_problem(app.extensions["preventvital"].db.engine)
    except SQLAlchemyError:
        return {"status": "error", "code": "database_access_unknown"}
    return {"status": "error", "code": found[0]} if found else {"status": "ok"}


def readiness(app: Flask) -> tuple[bool, dict]:
    ext = app.extensions["preventvital"]
    checks = {"emergency_recognition": _emergency_check(app),
              "database": _database_check(ext), "recovery": _recovery_check(app), "encryption": _keys_check(ext), "report_storage": _storage_check(ext)}
    if ext.cfg["APPLICATION"] == MEDIBOT and ext.cfg["ENV_NAME"] == "production":
        checks["database_access"] = _access_check(app)
    ready = all(c["status"] in ("ok", "disabled") for c in checks.values())
    number, release = version.of(ext.cfg["APPLICATION"])         # SEP-6: each application has its own
    return ready, {"status": "ready" if ready else "not_ready", "environment": ext.cfg["ENV_NAME"],
                   "version": number, "release": release, "commit": version.commit(), "checks": checks}


class JsonFormatter(logging.Formatter):
    """One JSON object per line. The message has already passed the redaction filter (core/logredact)."""

    def format(self, record: logging.LogRecord) -> str:
        out = {"ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"), "level": record.levelname,
               "logger": record.name, "msg": record.getMessage()}
        for key in ("request_id", "method", "route", "status", "duration_ms"):
            if hasattr(record, key):
                out[key] = getattr(record, key)
        if record.exc_info:
            out["exc_type"] = record.exc_info[0].__name__ if record.exc_info[0] else None
        return json.dumps(out, separators=(",", ":"))


def configure_logging(cfg: dict) -> None:
    if os.environ.get("PREVENTVITAL_LOG_FORMAT", "").lower() != "json":
        return
    from .core import logredact
    root = logging.getLogger()
    for h in root.handlers:
        h.setFormatter(JsonFormatter())
    logredact.install()


def init_ops(app: Flask) -> None:
    cfg = app.extensions["preventvital"].cfg
    configure_logging(cfg)
    from .core.filestore import open_store
    store = open_store(cfg, app.extensions["preventvital"].db)
    if store is not None:
        try:
            if store.adopt_existing():
                log.info("report storage from an earlier release adopted (persistence marker created)")
        except OSError:
            log.error("report storage could not be checked at start-up")

    @app.get("/api/ready")
    def ready():
        ok, body = readiness(app)
        resp = jsonify(body)
        resp.status_code = 200 if ok else 503
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.errorhandler(SQLAlchemyError)
    def _database_error(exc):
        log.error("database error on %s %s: %s", request.method, request.url_rule, type(exc).__name__)
        if request.path.startswith("/api/"):
            resp = jsonify({"error": "The service is temporarily unavailable. Nothing was changed. Please try again "
                                     "later. In an emergency call 112.", "code": "service_unavailable"})
            resp.status_code = 503
            resp.headers["Retry-After"] = "30"
            return resp
        name = "MediBot" if cfg["APPLICATION"] == MEDIBOT else "PreventVital"
        return (f"{name} is temporarily unavailable. In an emergency call 112.", 503,
                {"Content-Type": "text/plain; charset=utf-8", "Retry-After": "30"})

    if cfg.get("ACCESS_LOG"):
        @app.before_request
        def _t0():
            g.pv_t0 = time.perf_counter()

        @app.after_request
        def _access(resp):
            t0 = getattr(g, "pv_t0", None)
            if t0 is not None and not request.path.startswith("/static/"):
                access_log.info("request", extra={
                    "request_id": getattr(g, "request_id", None), "method": request.method,
                    "route": str(request.url_rule) if request.url_rule else "unmatched",
                    "status": resp.status_code, "duration_ms": round((time.perf_counter() - t0) * 1000, 1)})
            return resp
