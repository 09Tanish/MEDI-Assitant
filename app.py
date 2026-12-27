"""
MediBot – Flask application entry point.

Run:  python app.py      then open http://127.0.0.1:5000
"""
from __future__ import annotations

import logging
import os
import re
import secrets
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

from flask import Flask, Response, jsonify, render_template, request, session

from chatbot.engine import MAX_MESSAGE_LENGTH, MediBot
from chatbot.knowledge_retriever import KnowledgeBaseError
from chatbot.response_generator import DISCLAIMER, to_plain_text
from chatbot.storage import SessionStore
from medical_safety import SafetyPart
from preventvital import init_foundation, local_only
from preventvital.knowledge import content_policy
from preventvital.config import ENV_VAR, ConfigError, load_config, resolve_environment
from preventvital.ops import DEMO_NOTICE, EMERGENCY_REDUCED, emergency_layer_works

BASE_DIR = Path(__file__).resolve().parent
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("medibot")

DEVICE_COOKIE = "medibot_device"
_ID_RE = re.compile(r"^[a-f0-9]{32}$")


def _load_secret_key(env_name: str) -> str:
    """MEDIBOT_SECRET_KEY, else (never in production) a random key persisted next to the database."""
    env = os.environ.get("MEDIBOT_SECRET_KEY")
    if env:
        return env
    if env_name == "production":
        raise ConfigError("Unsafe production configuration: MEDIBOT_SECRET_KEY must be set (session signing key)")
    key_file = BASE_DIR / "database" / ".secret_key"
    if key_file.exists():
        return key_file.read_text().strip()
    key = secrets.token_hex(32)
    key_file.parent.mkdir(parents=True, exist_ok=True)
    key_file.touch(mode=0o600)
    key_file.write_text(key)
    return key


def bad_request(msg: str, code: int = 400):
    return jsonify({"error": msg}), code


def summary(conv: dict) -> dict:
    return {"id": conv["id"], "title": conv["title"], "updated_at": conv["updated_at"],
            "message_count": len(conv["messages"])}


class ChatContext:
    """What every MediBot route needs: the bot, the session store and the person's own session."""

    def __init__(self, bot: MediBot, store: SessionStore) -> None:
        self.bot, self.store = bot, store
        self._limited: MediBot | None = None

    def current_session(self) -> dict:
        if "sid" not in session:
            session["sid"] = uuid.uuid4().hex
            session.permanent = False
        owner = request.cookies.get(DEVICE_COOKIE)
        if not owner or not _ID_RE.match(owner):
            owner = uuid.uuid4().hex
            request.environ["medibot.new_device"] = owner
        return self.store.get(session["sid"], owner)

    def get_conversation(self, sess: dict, conv_id: str | None, create: bool = True):
        if isinstance(conv_id, str) and _ID_RE.match(conv_id) and (conv := self.store.open(sess, conv_id)):
            return conv
        return self.store.new_conversation(sess) if create else None

    def release(self):
        """Production: which medical entries are reviewed and released right now (AUD-02-003). Elsewhere None."""
        current = self.bot.safety.content_release
        return current() if current else None

    def limited(self, view) -> MediBot:
        """The chatbot over what `view` has released; without a view, the whole one."""
        if view is None:
            return self.bot
        if self._limited is None or self._limited.safety is not view.safety:
            self._limited = self.bot.over(view.safety)
        return self._limited

    def shown(self, messages: list[dict]) -> list[dict]:
        view = self.release()
        return [content_policy.stored_message(m, view) for m in messages]


def _notices(app: Flask) -> dict[str, str]:
    return {"emergency_notice": _emergency_notice(app), "demo_notice": DEMO_NOTICE if app.extensions["preventvital"].cfg["DEMO"] else ""}


def _emergency_notice(app: Flask) -> str:
    """Text for people when the emergency model is missing or cannot run; empty when every layer works (PO-02)."""
    return "" if emergency_layer_works(app) else EMERGENCY_REDUCED


def _page_routes(app: Flask, ctx: ChatContext) -> None:
    """Start page, health, answers to errors and the headers of every response."""
    bot = ctx.bot

    @app.get("/")
    def index():
        return render_template("index.html", disclaimer=DISCLAIMER, **_notices(app))

    @app.get("/api/health")
    def health():
        from chatbot import llm_adapter
        return jsonify({"status": "ok", "nlp_backend": bot.nlp.backend, "ollama_enabled": llm_adapter.is_enabled(),
                        "conditions": len(bot.kb["conditions"])})

    @app.after_request
    def set_device_cookie(resp):
        new_owner = request.environ.get("medibot.new_device")
        if new_owner:
            resp.set_cookie(DEVICE_COOKIE, new_owner, max_age=365 * 24 * 3600, httponly=True, samesite="Lax",
                            secure=app.config["SESSION_COOKIE_SECURE"])      # always in production (AUD-06-009)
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
        # Two applications, one server (governance/applications.json): below an address of PreventVital the page says
        # so; elsewhere nobody can know which one was meant, so it names neither.
        own = {r.rule.split("/")[1] for r in app.url_map.iter_rules() if r.endpoint.startswith("spa_")}
        ours = {"name": "PreventVital", "home": "/overview"} if request.path.split("/")[1] in own else {}
        return render_template("not_found.html", **ours, **_notices(app)), 404


def _chat_routes(app: Flask, ctx: ChatContext) -> None:
    """Chat and the symptom checker."""
    bot, store, current_session, get_conversation, release = ctx.bot, ctx.store, ctx.current_session, ctx.get_conversation, ctx.release

    @app.post("/api/chat")
    def chat():
        data = request.get_json(silent=True) or {}
        message = data.get("message")
        if not isinstance(message, str) or not message.strip():
            return bad_request("Message must be a non-empty string.")
        if len(message) > MAX_MESSAGE_LENGTH:
            return bad_request(f"Message is too long (max {MAX_MESSAGE_LENGTH} characters).")
        sess = current_session()
        conv = get_conversation(sess, data.get("conversation_id"))
        try:
            # Audit package 1 (AUD-01-004): the emergency and refusal decision is the one VITA uses, taken first.
            # MediBot's own answers, memory and appearance are unchanged.
            from preventvital.knowledge.answer import EMERGENCY_BANNER

            decision = bot.safety.decide(message)
            if decision.status == "ok":
                view = release()
                response = ctx.limited(view).respond(message, conv["state"], sess["profile"], safety_checked=True)
                if view:
                    response = content_policy.limit_chat(response, view)
                if decision.emergency_context and isinstance(response.get("blocks"), list):
                    response["blocks"].insert(0, {"kind": "warning", "level": "caution", "text": EMERGENCY_BANNER})
            else:
                response = decision.response
                if decision.status == "emergency":
                    bot.note_symptoms(message, conv["state"])
        except Exception:  # noqa: BLE001 - never leak internals; keep the safety net
            log.exception("Error while generating a response")
            return jsonify({"error": "Something went wrong. If this is an emergency, call 112 now."}), 500
        store.add_exchange(sess, conv, message.strip(), response)
        return jsonify({"conversation": summary(conv), "response": response,
                        "remembered_symptoms": [bot.checker.label(s) for s in conv["state"]["symptoms"]]})

    @app.get("/api/symptoms")
    def symptom_list():
        # The list of words stays complete in production: choosing an emergency symptom must still be recognised.
        view = release()
        released = view is None or any(k.startswith("medibot-kb/condition/") for k in view.released)
        return jsonify({"symptoms": bot.symptom_catalogue(), "results_released": released,
                        **({} if released else {"notice": content_policy.WITHHELD_TEXT.split(". ")[0] + ". No condition "
                                                "has been released, so this tool shows only emergency guidance."})})

    @app.post("/api/symptoms/check")
    def symptom_check():
        data = request.get_json(silent=True) or {}
        symptoms = data.get("symptoms")
        if not isinstance(symptoms, list) or not symptoms or len(symptoms) > 30:
            return bad_request("Provide a list of 1–30 symptoms.")
        if not all(isinstance(s, str) and len(s) <= 100 for s in symptoms):
            return bad_request("Each symptom must be text under 100 characters.")
        sess = current_session()
        conv = get_conversation(sess, data.get("conversation_id"))
        view = release()
        response = ctx.limited(view).check_symptoms(symptoms, conv["state"], sess["profile"])
        if view:
            response = content_policy.limit_chat(response, view)
        labels = ", ".join(bot.checker.label(s) if s in bot.kb["symptom_lexicon"] else s for s in symptoms)
        store.add_exchange(sess, conv, f"Symptom checker: {labels}", response)
        return jsonify({"conversation": summary(conv), "response": response,
                        "remembered_symptoms": [bot.checker.label(s) for s in conv["state"]["symptoms"]]})


def _conversation_routes(app: Flask, ctx: ChatContext) -> None:
    """The person's own conversations."""
    bot, store, current_session, get_conversation, shown = ctx.bot, ctx.store, ctx.current_session, ctx.get_conversation, ctx.shown

    @app.get("/api/conversations")
    def list_conversations():
        sess = current_session()
        convs = sorted(sess["conversations"].values(), key=lambda c: c["updated_at"], reverse=True)
        return jsonify({"conversations": [summary(c) for c in convs if c["messages"]], "persist": sess["persist"]})

    @app.post("/api/conversations")
    def new_conversation():
        sess = current_session()
        return jsonify({"conversation": summary(store.new_conversation(sess))}), 201

    @app.get("/api/conversations/<conv_id>")
    def get_conv(conv_id):
        sess = current_session()
        conv = get_conversation(sess, conv_id, create=False)
        if not conv:
            return bad_request("Conversation not found.", 404)
        return jsonify({"conversation": summary(conv), "messages": [
            {"role": m["role"], "text": m["text"], "response": m["response"], "ts": m["ts"]}
            for m in shown(conv["messages"])],
            "remembered_symptoms": [bot.checker.label(s) for s in conv["state"]["symptoms"]]})

    @app.delete("/api/conversations/<conv_id>")
    def delete_conv(conv_id):
        if not _ID_RE.match(conv_id):
            return bad_request("Invalid conversation id.")
        store.delete(current_session(), conv_id)
        return jsonify({"deleted": conv_id})

    @app.delete("/api/conversations")
    def delete_all():
        store.delete_all(current_session())
        return jsonify({"deleted": "all"})

    @app.get("/api/conversations/<conv_id>/export")
    def export_conv(conv_id):
        sess = current_session()
        conv = get_conversation(sess, conv_id, create=False)
        if not conv:
            return bad_request("Conversation not found.", 404)
        lines = ["MediBot conversation export", f"Exported: {datetime.now():%Y-%m-%d %H:%M}", "", DISCLAIMER, "", "-" * 60]
        for m in shown(conv["messages"]):
            when = datetime.fromtimestamp(m["ts"]).strftime("%H:%M")
            who = "You" if m["role"] == "user" else "MediBot"
            body = to_plain_text(m["response"]) if m.get("response") else m["text"]
            lines += [f"[{when}] {who}:", body, ""]
        name = f"medibot-chat-{time.strftime('%Y%m%d-%H%M')}.txt"
        return Response("\n".join(lines), mimetype="text/plain",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})


def _profile_routes(app: Flask, ctx: ChatContext) -> None:
    """Profile (for this session only) and settings."""
    store, current_session = ctx.store, ctx.current_session

    @app.get("/api/profile")
    def get_profile():
        sess = current_session()
        return jsonify({"profile": sess["profile"], "persist": sess["persist"]})

    @app.post("/api/profile")
    def set_profile():
        data = request.get_json(silent=True) or {}
        profile: dict = {}
        age = data.get("age")
        if age not in (None, ""):
            try:
                age = int(age)
            except (TypeError, ValueError):
                return bad_request("Age must be a whole number.")
            if not 0 <= age <= 120:
                return bad_request("Age must be between 0 and 120.")
            profile["age"] = age
        sex = data.get("sex")
        if sex:
            if sex not in ("female", "male", "intersex", "prefer_not_to_say"):
                return bad_request("Invalid value for sex.")
            profile["sex"] = sex
        for key in ("allergies", "conditions", "medications"):
            raw = data.get(key) or []
            if isinstance(raw, str):
                raw = raw.split(",")
            if not isinstance(raw, list):
                return bad_request(f"{key} must be a list or comma-separated text.")
            items = [str(x).strip()[:80] for x in raw if str(x).strip()][:20]
            if items:
                profile[key] = items
        store.set_profile(current_session(), profile)     # kept with the session only, never with saved conversations
        return jsonify({"profile": profile})

    @app.delete("/api/profile")
    def clear_profile():
        store.set_profile(current_session(), {})
        return jsonify({"profile": {}})

    @app.post("/api/settings")
    def settings():
        data = request.get_json(silent=True) or {}
        if "persist" not in data or not isinstance(data["persist"], bool):
            return bad_request("'persist' must be true or false.")
        sess = current_session()
        if data["persist"] and store.may_save() is False and not store.has_saved(sess):
            return bad_request("Saving chats is not available: it has not been approved for use yet. Your chat stays until you "
                               "close it, and chats you saved before can still be read, exported and deleted.", 403)
        store.set_persist(sess, data["persist"])
        return jsonify({"persist": sess["persist"]})


def _content_routes(app: Flask, ctx: ChatContext) -> None:
    """Reference content."""
    release = ctx.release

    @app.get("/api/content/<section>")
    def content(section):
        name = {"faq": "faqs", "first-aid": "first_aid", "tips": "health_tips", "medications": "medications",
                "conditions": "conditions"}.get(section)
        if name is None:
            return bad_request("Unknown section.", 404)
        view = release()
        items = ctx.limited(view).kb[name]
        if section == "conditions":
            items = [{"id": c["id"], "name": c["name"], "category": c["category"], "description": c["description"]}
                     for c in items]
        return jsonify(content_policy.content_section(view, section, items) if view else {"items": items})


def create_app(db_path: str | None = None, kb_path: str | None = None, *,
               env: str | None = None, overrides: dict | None = None) -> Flask:
    """Build the app. `env` selects development | testing | production (else PREVENTVITAL_ENV; there is no default)."""
    env = resolve_environment(env)
    load_config(env, db_path=db_path, overrides=overrides)      # an unsafe configuration stops here, before anything runs
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=_load_secret_key(env),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=bool(os.environ.get("RENDER")),  # HTTPS-only cookies when hosted on Render
        MAX_CONTENT_LENGTH=64 * 1024,
        JSON_SORT_KEYS=False,
    )
    try:
        safety = app.extensions["medical_safety"] = SafetyPart(kb_path)       # one for both applications
        bot = MediBot(safety=safety)
    except KnowledgeBaseError as exc:
        log.error("Cannot start MediBot: %s", exc)
        raise
    app.extensions["medibot"] = bot
    # Accounts, consent, privacy and security (/api/v1), and the shared memory of the chat (AUD-01-011).
    init_foundation(app, db_path=db_path, env_name=env, overrides=overrides)

    ctx = ChatContext(bot, app.extensions["medibot_store"])
    for register in (_page_routes, _chat_routes, _conversation_routes, _profile_routes, _content_routes):
        register(app, ctx)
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
    host = os.environ.get("MEDIBOT_HOST") or "127.0.0.1"
    port = int(os.environ.get("MEDIBOT_PORT", "5000"))
    # Development is chosen by itself only while nobody else can reach the server (AUD-06-005).
    local = "development" if local_only.is_local(host) and not os.environ.get(ENV_VAR) else None
    if problems := local_only.serving_problems(resolve_environment(local), [host], local_only.debug_asked_for(),
                                               os.environ.get("PREVENTVITAL_DEMO") == "1"):
        raise SystemExit("Not started: " + "; ".join(problems))
    application = create_app(env=local)
    if notice := _emergency_notice(application):
        print(f"\n{'!' * 78}\n{notice}\nHow to install it: README.md, Quick start.\n{'!' * 78}\n", file=sys.stderr, flush=True)
    if os.environ.get("PREVENTVITAL_DEMO") == "1":
        _load_search(application)
    # Never a console in the browser: the debugger may show an error, not run code (IR-06).
    application.run(host=host, port=port, debug=os.environ.get("MEDIBOT_DEBUG") == "1", **local_only.DEBUGGER)
