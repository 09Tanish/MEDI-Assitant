"""
PreventVital on its own (SEP-3): accounts, reports, VITA AI and every page, without the separate chatbot of this repository.
`python run_preventvital.py` on this computer, `gunicorn "preventvital_app:create_app()"` on a server.
"""
from __future__ import annotations

from flask import Flask, redirect

from medical_safety import SafetyPart
from preventvital import init_foundation, server
from preventvital.config import PREVENTVITAL, load_config, resolve_environment


def create_app(db_path: str | None = None, *, env: str | None = None, overrides: dict | None = None) -> Flask:
    """`env`: development | testing | production (else PREVENTVITAL_ENV; there is no default)."""
    env = resolve_environment(env)
    cfg = load_config(env, db_path=db_path, overrides=overrides, application=PREVENTVITAL)      # an unsafe one stops here
    app = server.new_app(__name__, PREVENTVITAL, server.load_signing_key(env, PREVENTVITAL))
    app.extensions["medical_safety"] = SafetyPart()
    init_foundation(app, cfg=cfg)
    server.refuse_without_safety(app)

    @app.get("/")
    def start_page():
        return redirect("/overview")        # which asks for the sign-in when nobody is signed in

    server.common_routes(app, lambda path: {"name": "PreventVital", "home": "/overview"})
    return app
