"""
PreventVital foundation: accounts, consent, privacy and security for MediBot/VITA.

`init_foundation(app)` is called from app.create_app(). The existing anonymous
MediBot chatbot (chatbot/ package and /api/* routes) is left unchanged; the
new account features live under /api/v1.
"""
from __future__ import annotations

import logging
from pathlib import Path
from dataclasses import dataclass

from flask import Flask

from .accounts.mailer import Mailer, build_mailer
from .accounts.passwords import Passwords
from .config import BASE_DIR, load_config
from .core import crypto, logredact
from .core.db import Database, close_session
from .core.ratelimit import RateLimiter

log = logging.getLogger(__name__)


@dataclass
class PreventVital:
    cfg: dict
    db: Database
    limiter: RateLimiter
    mailer: Mailer
    passwords: Passwords


def _data_keys(cfg: dict) -> list[str]:
    if cfg["DATA_KEYS"]:
        return cfg["DATA_KEYS"]
    if cfg["ENV_NAME"] == "testing":
        # Fixed, clearly fake key for automated tests only.
        return ["testing-only-key-never-use-for-real-data-0000"]
    return [crypto.development_key(BASE_DIR)]


def _register_pages(app: Flask) -> None:
    from flask import render_template

    @app.get("/labs")
    def labs_page():
        # Static shell; all data is loaded by static/js/labs.js through the authenticated API.
        photos = bool(app.extensions["preventvital"].cfg.get("LAB_PHOTO_UPLOADS"))
        return render_template("labs.html", photo_uploads=photos)

    @app.get("/knowledge")
    def knowledge_page():
        # Static shell; questions go to /api/v1/knowledge/ask from static/js/knowledge.js.
        return render_template("knowledge.html")

    @app.get("/knowledge/admin")
    def knowledge_admin_page():
        # Static shell only; every action goes through role-checked /api/v1/admin/knowledge endpoints.
        return render_template("knowledge_admin.html")

    @app.get("/vital-score")
    def vital_score_page():
        # Static shell; static/js/vital_score.js mounts the reusable score component from the authenticated API.
        return render_template("vital_score.html")

    @app.get("/risks")
    def risks_page():
        # Static shell; static/js/risk_insights.js mounts the reusable Health Risk Insights component.
        return render_template("risks.html")

    @app.get("/programs")
    def programs_page():
        # Static shell; static/js/programs.js mounts the reusable Preventive Programs component.
        return render_template("programs.html")

    @app.get("/health-profile")
    def health_profile_page():
        # Static shell; static/js/health_profile.js mounts the reusable health-profile components.
        return render_template("health_profile.html")

    @app.get("/validation")
    def validation_page():
        # Phase 9B: public research / validation dashboard (measured values only; no personal data).
        return render_template("validation.html")

    @app.get("/review")
    def review_page():
        # Phase 9B: clinician review portal shell; every action is enforced by role in the API.
        return render_template("review.html")

    # Phase 10: the React interface (frontend/, built into static/app). Same origin; every data call goes through
    # the authenticated API with the existing session cookie and CSRF header. The bundle is loaded as external
    # module scripts and stylesheets only (script-src 'self'); style-src adds a per-response nonce, see _spa.
    spa_pages = {"/vita": ("vita", "VITA AI"), "/overview": ("overview", "Overview"), "/settings": ("settings",
                                                                                                    "Settings")}

    def _spa(page: str, title: str):
        import secrets

        from flask import make_response

        from .core.security import CSP
        nonce = secrets.token_urlsafe(18)
        resp = make_response(render_template("spa.html", page=page, title=title, assets=spa_assets(app),
                                             favicon=brand_favicon(app), style_nonce=nonce))
        # The only CSP difference from every other page: a per-response nonce for the scroll-lock <style> element
        # that the interface's dialogs and menus insert. Scripts stay 'self' only; no 'unsafe-inline' anywhere.
        resp.headers["Content-Security-Policy"] = CSP.replace("style-src 'self'", f"style-src 'self' 'nonce-{nonce}'")
        return resp

    for path, (page, title) in spa_pages.items():
        app.add_url_rule(path, f"spa_{page}", (lambda p=page, t=title: _spa(p, t)), methods=["GET"])


def spa_assets(app: Flask) -> dict:
    """Entry script and stylesheets from the Vite manifest (re-read when the build changes)."""
    import json
    manifest = Path(app.static_folder) / "app" / ".vite" / "manifest.json"
    try:
        mtime = manifest.stat().st_mtime
    except OSError:
        return {"js": None, "css": []}
    cached = app.extensions.get("pv_spa_manifest")
    if not cached or cached[0] != mtime:
        entry = json.loads(manifest.read_text(encoding="utf-8")).get("index.html", {})
        cached = (mtime, {"js": entry.get("file"), "css": list(entry.get("css", []))})
        app.extensions["pv_spa_manifest"] = cached
    return cached[1]


def brand_favicon(app: Flask) -> str:
    """The supplied PreventVital symbol once installed (frontend/scripts/brand-assets.mjs), else the existing icon."""
    brand = Path(app.static_folder) / "brand"
    for name in ("preventvital-favicon.png", "preventvital-symbol.svg", "preventvital-symbol.png",
                 "preventvital-logo.svg"):
        if (brand / name).exists():
            return f"brand/{name}"
    return "favicon.svg"


def init_foundation(app: Flask, db_path: str | None = None, env_name: str | None = None,
                    overrides: dict | None = None) -> PreventVital:
    cfg = load_config(env_name, db_path=db_path, overrides=overrides)
    logredact.install()
    crypto.set_keyring(crypto.KeyRing(_data_keys(cfg)))

    # Imported here so models see the keyring module already configured.
    from . import cli, privacy  # noqa: F401  (privacy registers erasure handlers)
    from .api import bp
    from .labs import api as _labs_api  # noqa: F401  (registers /api/v1/labs routes and lab erasure handlers)
    from .knowledge import api as _knowledge_api  # noqa: F401  (registers /api/v1/knowledge routes; no index work)
    from .clinical import api as _clinical_api  # noqa: F401  (clinical rule readiness and governance routes)
    from .interpretation import api as _interp_api  # noqa: F401  (interpretation, cards, trends; erasure handlers)
    from .score import api as _score_api  # noqa: F401  (Vital Score, governance; deletion and erasure handlers)
    from .risk import api as _risk_api  # noqa: F401  (Health Risk Engine, governance; deletion and erasure handlers)
    from .programs import api as _programs_api  # noqa: F401  (programs, enrollment; deletion and erasure handlers)
    from .health import api as _health_api  # noqa: F401  (vital signs, lifestyle, history, goals; erasure handlers)
    from .assurance import api as _assurance_api  # noqa: F401  (Phase 9B: gates, incidents, review; erasure handler)
    from .vita import api as _vita_api  # noqa: F401  (Phase 10: VITA messages, context, conversations; erasure)
    from .core.security import init_security

    db = Database(cfg["DATABASE_URL"])
    if cfg["AUTO_MIGRATE"]:
        from .migrate import upgrade
        upgrade(cfg["DATABASE_URL"])

    ext = PreventVital(cfg=cfg, db=db, limiter=RateLimiter(), mailer=build_mailer(cfg["MAIL_TRANSPORT"]),
                       passwords=Passwords(cfg))
    app.extensions["preventvital"] = ext
    app.config["PREVENTVITAL_ENV"] = cfg["ENV_NAME"]
    init_security(app, cfg)
    app.register_blueprint(bp)
    _register_pages(app)
    app.teardown_appcontext(close_session)
    app.cli.add_command(cli.group)
    log.info("PreventVital foundation ready (env=%s, db=%s)", cfg["ENV_NAME"], db.engine.dialect.name)
    return ext
