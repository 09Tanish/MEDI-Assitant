"""
PreventVital foundation: accounts, consent, privacy and security.

`init_foundation(app)` is called by every start (server.py). MediBot (chatbot/, medibot_app.py and the /api/* routes) is a
separate application: on its own it gets the shared part (database, keys, limits, release locks, emergency decision)
without the accounts, pages and /api/v1 of PreventVital.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from flask import Flask

from medical_safety import SafetyPart

from .accounts.mailer import Mailer, build_mailer
from .accounts.passwords import Passwords
from .accounts.tasks import AccountTasks
from . import local_only
from .config import BASE_DIR, MEDIBOT, PREVENTVITAL, load_config
from .core import crypto, logredact
from .core.db import Database, close_session
from .core.ratelimit import RateLimiter, SharedRateLimiter

log = logging.getLogger(__name__)


@dataclass
class PreventVital:
    cfg: dict
    db: Database
    limiter: SharedRateLimiter      # everything under /api/v1
    chat_limiter: RateLimiter       # the anonymous chat, which may not depend on the database
    mailer: Mailer
    passwords: Passwords
    tasks: AccountTasks


def _data_keys(cfg: dict) -> list[str]:
    if cfg["DATA_KEYS"]:
        return cfg["DATA_KEYS"] + cfg.get("READ_KEYS", [])
    if cfg["ENV_NAME"] == "testing":
        # Fixed, clearly fake key for automated tests only.
        return ["testing-only-key-never-use-for-real-data-0000", *cfg.get("READ_KEYS", [])]
    return [crypto.development_key(BASE_DIR), *cfg.get("READ_KEYS", [])]


def _register_pages(app: Flask) -> None:
    from flask import redirect, render_template

    def _photos() -> bool:
        return bool(app.extensions["preventvital"].cfg.get("LAB_PHOTO_UPLOADS"))

    # Until audit package 6 (AUD-01-005) nine pages existed a second time, server-rendered, at /classic/<page>. Every
    # function of theirs is in the React pages; old links and bookmarks lead there.
    earlier = ("labs", "knowledge", "knowledge/admin", "vital-score", "risks", "programs", "health-profile", "validation",
               "review")
    for name in earlier:
        app.add_url_rule(f"/classic/{name}", "classic_" + name.replace("/", "_").replace("-", "_"),
                         lambda name=name: redirect(f"/{name}", 301), methods=["GET"])

    # Phase 10/12: the React interface (frontend/, built into static/app). Same origin; every data call goes through
    # the authenticated API with the existing session cookie and CSRF header. The bundle is loaded as external
    # module scripts and stylesheets only (script-src 'self'); style-src adds a per-response nonce, see _spa.
    spa_pages = {
        "/vita": ("vita", "VITA AI"), "/overview": ("overview", "Home"), "/settings": ("settings", "Settings"),
        "/my-data": ("my-data", "My Data"),
        "/labs": ("labs", "My Reports"), "/trends": ("trends", "My Trends"),
        "/health-profile": ("health-profile", "Health Profile"), "/vital-score": ("vital-score", "Vital Score"),
        "/risks": ("risks", "Risk Insights"), "/programs": ("programs", "Preventive Programs"),
        "/knowledge": ("knowledge", "Medical Knowledge"), "/review": ("review", "Clinical Review"),
        "/validation": ("validation", "Validation Status"), "/research": ("research", "Research Admin"),
        "/knowledge/admin": ("knowledge-admin", "Knowledge Admin"),
        "/data-quality": ("data-quality", "Data Quality"),
        # Phase 22
        "/body": ("body", "My Body"), "/heart": ("heart", "Heart Health"), "/care-plan": ("care-plan", "Care Plan"),
        "/workspace": ("workspace", "Staff Workspace"),
        # UX-10: staff pages; every call behind them checks the role.
        "/suspension": ("suspension", "Emergency Stop"), "/invitations": ("invitations", "Invitations"),
        # Audit package 2: account recovery and creation. The links in account mail lead to the last two.
        "/account/forgot-password": ("forgot-password", "Forgot Password"),
        "/account/create": ("create-account", "Create Account"),
        "/account/reset-password": ("reset-password", "New Password"),
        "/account/confirm": ("confirm-account", "Finish Account"),
    }

    def _spa(path: str, page: str, title: str):
        policy = app.extensions["preventvital"].cfg["ILLUSTRATION_POLICY"]
        import secrets

        from flask import make_response

        from .core.security import CSP
        from .ops import DEMO_NOTICE, EMERGENCY_REDUCED, emergency_layer_works
        nonce = secrets.token_urlsafe(18)
        resp = make_response(render_template("spa.html", page=page, title=title, assets=spa_assets(app),
                                             favicon=brand_favicon(app), style_nonce=nonce,
                                             photo_uploads=_photos(),
                                             illustration_policy=policy, ui_languages=_ui_languages(),
                                             emergency_notice="" if emergency_layer_works(app) else EMERGENCY_REDUCED,
                                             demo_notice=DEMO_NOTICE if app.extensions["preventvital"].cfg["DEMO"] else ""))
        # The only CSP difference from every other page: a per-response nonce for the scroll-lock <style> element
        # that the interface's dialogs and menus insert. Scripts stay 'self' only; no 'unsafe-inline' anywhere.
        resp.headers["Content-Security-Policy"] = CSP.replace("style-src 'self'", f"style-src 'self' 'nonce-{nonce}'")
        resp.headers["Cache-Control"] = "no-store"       # a page is never kept: it is per response (nonce) and notices
        return resp

    def _ui_languages() -> str:
        return ("en,hi,te" if app.extensions["preventvital"].cfg["UI_TRANSLATION_POLICY"] == "draft_labelled" else "en")

    # Phase 13: unreviewed medical illustrations are research/demonstration material. With the policy "off" (the
    # production default) the files are not served at all, not merely hidden by the interface.
    @app.before_request
    def _illustration_policy():
        from flask import abort, request

        from .core.security import static_file
        if ((static_file(request.path) or "").startswith("illustrations/")
                and app.extensions["preventvital"].cfg["ILLUSTRATION_POLICY"] != "research_labelled"):
            abort(404)
        return None

    # UX-01: the catalogue of interface parts (invented data) is for developers. In production there is no such address.
    if app.extensions["preventvital"].cfg["ENV_NAME"] in ("development", "testing"):
        spa_pages["/dev/catalogue"] = ("catalogue", "Part catalogue")

    for path, (page, title) in spa_pages.items():
        app.add_url_rule(path, f"spa_{page.replace('-', '_')}", (lambda p=path, g=page, t=title: _spa(p, g, t)),
                         methods=["GET"])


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


def _account_routes() -> None:
    """Importing these registers the routes, erasure handlers and access rules of PreventVital."""
    # Imported here so models see the keyring module already configured.
    from . import cli, privacy  # noqa: F401  (privacy registers erasure handlers)
    from . import api  # noqa: F401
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
    from .dataquality import api as _dq_api  # noqa: F401  (Phase 20: data quality; deletion and erasure handlers)
    from .cardio import api as _cardio_api  # noqa: F401  (Phase 23: model registry, eligibility; no estimates)
    from .experience import api as _experience_api  # noqa: F401  (Phase 22: body explorer, care notes, export)
    from .dataexport import api as _dataexport_api  # noqa: F401  (everything about one person, for that person)
    from .pilot import api as _pilot_api  # noqa: F401  (invitations, enrolment, withdrawal, emergency stop; off by default)
    from .operations import api as _operations_api  # noqa: F401  (security status for administrators)
    from .experience import combined  # noqa: F401  (one answer for Home and for Trends; uses the views above)


def init_foundation(app: Flask, db_path: str | None = None, env_name: str | None = None,
                    overrides: dict | None = None, *, cfg: dict | None = None) -> PreventVital:
    """`cfg`: settings that were read before, with the APPLICATION that this server runs. Without them: both."""
    cfg = cfg or load_config(env_name, db_path=db_path, overrides=overrides)
    own, chats = cfg["APPLICATION"] != MEDIBOT, cfg["APPLICATION"] != PREVENTVITAL
    logredact.install()
    crypto.set_keyring(crypto.KeyRing(_data_keys(cfg)))

    if own:
        _account_routes()
    from .core.security import init_security

    db = Database(cfg["DATABASE_URL"], cfg["DB_STATEMENT_TIMEOUT_MS"])
    if cfg["AUTO_MIGRATE"]:
        from .migrate import upgrade
        upgrade(cfg["DATABASE_URL"])

    ext = PreventVital(cfg=cfg, db=db, limiter=SharedRateLimiter(db, app.config["SECRET_KEY"]),
                       chat_limiter=RateLimiter(), mailer=build_mailer(cfg["MAIL_TRANSPORT"]), passwords=Passwords(cfg),
                       tasks=AccountTasks(app, inline=cfg["ACCOUNT_TASKS_INLINE"]))
    app.extensions["preventvital"] = ext
    app.config["PREVENTVITAL_ENV"] = cfg["ENV_NAME"]
    local_only.install(app, cfg["ENV_NAME"])     # IR-06: outside production, only this computer is answered
    init_security(app, cfg)
    from .operations.metrics import init_metrics
    init_metrics(app)                        # audit package 6: first, so that refused requests are counted as well
    from .core.admission import init_admission
    init_admission(app)                      # Phase 17: never more requests at once than connections can carry
    if chats:
        from .operations.anonymous import init_anonymous_protection
        init_anonymous_protection(app, cfg)      # Phase 24: limits, encryption and retention for the original chat
    from .assurance.access import init_access
    init_access(app)                         # RB-3: every API route is locked by the release gates of its capability
    from .ops import init_ops
    init_ops(app)   # Phase 13: /api/ready, safe database-failure responses, structured logs
    part = app.extensions.get("medical_safety")
    if part is None:                            # the emergency decision never waits for another application (SEP-2)
        part = app.extensions["medical_safety"] = SafetyPart()
    from .knowledge import content_policy
    from .knowledge.emergency_semantic import attach
    from .knowledge.safety import precheck
    part.decision = precheck
    content_policy.attach(app, part, cfg)   # AUD-02-003: production serves reviewed and released content only
    attach(app, part, cfg)   # Phase 19, AUD-00-007: loads on the first message or readiness check
    if own:
        from .api import bp
        from .cli import group
        app.register_blueprint(bp)
        _register_pages(app)
        app.cli.add_command(group)
    app.teardown_appcontext(close_session)
    log.info("PreventVital foundation ready (env=%s, db=%s, application=%s)", cfg["ENV_NAME"], db.engine.dialect.name,
             cfg["APPLICATION"])
    return ext
