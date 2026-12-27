"""
PreventVital and MediBot together in one server, as before SEP-3. Each also starts on its own: `run_preventvital.py`,
`run_medibot.py`.

Run:  python app.py      then open http://127.0.0.1:5000
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

from flask import Flask

import medibot_app
from chatbot import llm_adapter
from preventvital import init_foundation, server
from preventvital.config import BOTH, load_config, resolve_environment

BASE_DIR = Path(__file__).resolve().parent
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def _load_secret_key(env_name: str) -> str:
    return server.load_signing_key(env_name, BOTH, BASE_DIR)


def create_app(db_path: str | None = None, kb_path: str | None = None, *,
               env: str | None = None, overrides: dict | None = None) -> Flask:
    """Build the app. `env` selects development | testing | production (else PREVENTVITAL_ENV; there is no default)."""
    env = resolve_environment(env)
    load_config(env, db_path=db_path, overrides=overrides)      # an unsafe configuration stops here, before anything runs
    app = server.new_app(__name__, BOTH, _load_secret_key(env))
    bot = medibot_app.new_bot(app, kb_path)                     # also makes the shared safety part, one for both
    # Accounts, consent, privacy and security (/api/v1), and the shared memory of the chat (AUD-01-011).
    init_foundation(app, db_path=db_path, env_name=env, overrides=overrides)
    medibot_app.register(app, bot)
    own = {r.rule.split("/")[1] for r in app.url_map.iter_rules() if r.endpoint.startswith("spa_")}
    # Two applications, one server (governance/applications.json): below an address of PreventVital the page says so;
    # elsewhere nobody can know which one was meant, so it names neither.
    server.common_routes(app, lambda path: {"name": "PreventVital", "home": "/overview"} if path.split("/")[1] in own else {},
                         rephrasing=llm_adapter.is_enabled)
    return app


def _load_search(application) -> None:
    """The first start after the setup builds the word index of the library. Do it before the first visitor, as
    deploy/gunicorn.conf.py does: a visitor who waits for it keeps everybody else from writing to SQLite."""
    from preventvital.knowledge.service import get_service
    print("Loading the medical library ...", flush=True)
    try:
        get_service(application).warm()
    except Exception as exc:  # noqa: BLE001 - the emergency check does not need it, and the first question tries again
        print(f"Not loaded in advance: {type(exc).__name__}", file=sys.stderr, flush=True)


if __name__ == "__main__":
    server.serve(create_app, BOTH, _load_search)
