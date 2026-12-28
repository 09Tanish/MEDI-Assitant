"""
What every start of this repository has in common (SEP-3): `preventvital_app.py`, `medibot_app.py` and `app.py` (both).

A start names its APPLICATION: which cookie it signs, with which key, which files it serves and whose name its error pages
carry. Two applications on one computer need two cookie names, because a browser sends its cookies to every port.
`docs/architecture/PREVENTVITAL_MEDIBOT_SEPARATION.md` section 19 describes the settings.
"""
from __future__ import annotations

import logging
import os
import secrets
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from flask import Flask, abort, jsonify, render_template, request

from medical_safety import SafetyPart

from . import local_only
from .config import BASE_DIR, BOTH, ENV_VAR, MEDIBOT, PREVENTVITAL, ConfigError, resolve_environment, signing_key
from .core.crypto import keep_first
from .core.security import static_file
from .core.staticfiles import init_static
from .ops import DEMO_NOTICE, EMERGENCY_REDUCED, emergency_layer_works

log = logging.getLogger("preventvital.server")
NEUTRAL_FILES = ("favicon.svg", "not-found.css")


@dataclass(frozen=True)
class Application:
    key: str
    cookie: str                     # the signed session cookie; production puts __Host- in front
    key_file: str                   # development only, in database/
    prefix: str                     # of the settings for host, port and debugger
    port: int
    files: tuple[str, ...] = ()     # what /static/ serves besides NEUTRAL_FILES; empty = everything


APPLICATIONS = {a.key: a for a in (
    Application(BOTH, "session", ".secret_key", "MEDIBOT", 5000),
    Application(PREVENTVITAL, "preventvital_session", ".secret_key", "PREVENTVITAL", 5000,
                ("app/", "brand/", "illustrations/", "diagrams/")),
    Application(MEDIBOT, "medibot_session", ".medibot_secret_key", "MEDIBOT", 5001, ("css/", "js/", "vendor/")))}


def load_signing_key(env_name: str, application: str, base_dir: Path = BASE_DIR) -> str:
    """The key of the session cookie, else (never in production) a random one kept next to the database."""
    name, value = signing_key(application)
    if value:
        return value
    if env_name == "production":
        raise ConfigError(f"Unsafe production configuration: {name} must be set (session signing key)")
    key_file = base_dir / "database" / APPLICATIONS[application].key_file
    return keep_first(key_file, secrets.token_hex(32))


def new_app(import_name: str, application: str, secret: str) -> Flask:
    this = APPLICATIONS[application]
    app = Flask(import_name, root_path=str(BASE_DIR))
    app.config.update(
        SECRET_KEY=secret,
        SESSION_COOKIE_NAME=this.cookie,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=bool(os.environ.get("RENDER")),  # HTTPS-only cookies when hosted on Render
        MAX_CONTENT_LENGTH=64 * 1024,
        JSON_SORT_KEYS=False,
    )
    init_static(app)
    if this.files:
        @app.before_request
        def _own_files_only():
            name = static_file(request.path)
            if name is not None and not name.startswith(this.files) and name not in NEUTRAL_FILES:
                abort(404)
    return app


def bad_request(msg: str, code: int = 400):
    return jsonify({"error": msg}), code


def emergency_notice(app: Flask) -> str:
    """Text for people when the emergency model is missing or cannot run; empty when every layer works (PO-02)."""
    return "" if emergency_layer_works(app) else EMERGENCY_REDUCED


def notices(app: Flask) -> dict[str, str]:
    return {"emergency_notice": emergency_notice(app),
            "demo_notice": DEMO_NOTICE if app.extensions["preventvital"].cfg["DEMO"] else ""}


def common_routes(app: Flask, page_of: Callable[[str], dict], *, rephrasing: Callable[[], bool] = lambda: False) -> None:
    """Liveness, the headers of every response, and answers to errors. `page_of(path)` gives the name and the start page
    of the application that an unknown address belongs to, or nothing when nobody can know."""
    part: SafetyPart = app.extensions["medical_safety"]

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "nlp_backend": part.nlp.backend, "ollama_enabled": rephrasing(),
                        "conditions": len(part.kb["conditions"])})

    @app.after_request
    def _headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        return resp

    @app.errorhandler(413)
    def too_large(_):
        return bad_request("Request is too large.", 413)

    @app.errorhandler(405)
    def wrong_method(exc):
        if not request.path.startswith("/api/"):
            return exc.get_response()
        resp, status = bad_request("This address does not take that method.", 405)
        resp.headers["Allow"] = ", ".join(sorted(exc.valid_methods or ()))
        return resp, status

    @app.errorhandler(404)
    def not_found(_):
        if request.path.startswith("/api/"):
            return bad_request("Not found.", 404)
        return render_template("not_found.html", **page_of(request.path), **notices(app)), 404


def refuse_without_safety(app: Flask) -> None:
    """An application on its own never starts without the shared decision about emergencies, and in production not without
    the emergency model and the release records (risk R3 of the separation study)."""
    part, cfg = app.extensions.get("medical_safety"), app.extensions["preventvital"].cfg
    if part is None or part.decision is None:
        raise ConfigError("Not started: the shared safety decision is not connected")
    if cfg["ENV_NAME"] != "production":
        return
    from .assurance import registry
    from .knowledge.emergency_model import DEFAULT_DIR, problem
    if part.semantic_emergency is None or part.content_release is None:
        raise ConfigError("Not started: the emergency model or the release of medical texts is not connected")
    if bad := problem(cfg.get("EMERGENCY_MODEL_DIR") or DEFAULT_DIR):
        raise ConfigError(f"Not started: emergency model: {bad} (python tools/fetch_emergency_model.py)")
    try:
        registry.get()
    except Exception as exc:  # noqa: BLE001 - whatever is wrong with them, nothing may be released
        raise ConfigError(f"Not started: the release records cannot be read ({type(exc).__name__})") from exc


def load_search(app: Flask) -> None:
    """The first start after the setup builds the word index of the library. Do it before the first visitor, as
    deploy/gunicorn.conf.py does: a visitor who waits for it keeps everybody else from writing to SQLite."""
    from .knowledge.service import get_service
    print("Loading the medical library ...", flush=True)
    try:
        get_service(app).warm()
    except Exception as exc:  # noqa: BLE001 - the emergency check does not need it, and the first question tries again
        print(f"Not loaded in advance: {type(exc).__name__}", file=sys.stderr, flush=True)


def serve(create_app: Callable[..., Flask], application: str, prepare: Callable[[Flask], None] | None = None) -> None:
    """`python app.py`, `python run_preventvital.py` and `python run_medibot.py`."""
    this, own_env = APPLICATIONS[application], ENV_VAR
    if application == MEDIBOT and os.environ.get("MEDIBOT_ENV"):
        own_env = "MEDIBOT_ENV"
    host = os.environ.get(f"{this.prefix}_HOST") or "127.0.0.1"
    port = int(os.environ.get(f"{this.prefix}_PORT") or this.port)
    # Development is chosen by itself only while nobody else can reach the server (AUD-06-005).
    local = "development" if local_only.is_local(host) and not os.environ.get(own_env) else None
    env = local or os.environ.get(own_env)
    if problems := local_only.serving_problems(resolve_environment(env), [host], local_only.debug_asked_for(),
                                               os.environ.get("PREVENTVITAL_DEMO") == "1"):
        raise SystemExit("Not started: " + "; ".join(problems))
    app = create_app(env=env)
    if notice := emergency_notice(app):
        print(f"\n{'!' * 78}\n{notice}\nHow to install it: README.md, Quick start.\n{'!' * 78}\n", file=sys.stderr, flush=True)
    if prepare:     # every start, as in production: no visitor waits for the library (PO-06)
        prepare(app)
    # Never a console in the browser: the debugger may show an error, not run code (IR-06).
    app.run(host=host, port=port, debug=os.environ.get(f"{this.prefix}_DEBUG") == "1", **local_only.DEBUGGER)
