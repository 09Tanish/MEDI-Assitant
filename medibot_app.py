"""
MediBot on its own (SEP-3): the anonymous chat, its symptom checker and its saved chats. No accounts, no page and no address
of another application. `python run_medibot.py` on this computer, `gunicorn "medibot_app:create_app()"` on a server.

It uses the shared emergency decision, release locks, encryption and rate limits, and it does not start without them.
`register` adds the same routes to `app.py`, which starts both applications together.
"""
from __future__ import annotations

import logging
import re
import time
import uuid
from datetime import datetime

import click
from flask import Flask, Response, current_app, jsonify, render_template, request, session
from flask.cli import AppGroup
from sqlalchemy.exc import SQLAlchemyError

from chatbot import llm_adapter
from chatbot.engine import MAX_MESSAGE_LENGTH, MediBot
from chatbot.knowledge_retriever import KnowledgeBaseError
from chatbot.response_generator import DISCLAIMER, to_plain_text
from chatbot.storage import SessionStore
from medical_safety import SafetyPart
from medibot_settings import environment, load_settings
from preventvital import init_foundation, server
from preventvital.config import MEDIBOT, ConfigError
from preventvital.knowledge import content_policy
from preventvital import data_access
from preventvital.server import bad_request

log = logging.getLogger("medibot")

DEVICE_COOKIE = "medibot_device"
_ID_RE = re.compile(r"^[a-f0-9]{32}$")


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


def _page_routes(app: Flask, ctx: ChatContext) -> None:
    """The start page, and the cookie that saved chats hang on."""

    @app.get("/")
    def index():
        return render_template("index.html", disclaimer=DISCLAIMER, **server.notices(app))

    @app.after_request
    def set_device_cookie(resp):
        new_owner = request.environ.get("medibot.new_device")
        if new_owner:
            resp.set_cookie(DEVICE_COOKIE, new_owner, max_age=365 * 24 * 3600, httponly=True, samesite="Lax",
                            secure=app.config["SESSION_COOKIE_SECURE"])      # always in production (AUD-06-009)
        return resp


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


def new_bot(app: Flask, kb_path: str | None = None) -> MediBot:
    """MediBot over the shared safety part of this server, which is made here."""
    try:
        app.extensions["medical_safety"] = SafetyPart(kb_path)
        bot = app.extensions["medibot"] = MediBot(safety=app.extensions["medical_safety"])
    except KnowledgeBaseError as exc:
        log.error("Cannot start MediBot: %s", exc)
        raise
    return bot


def register(app: Flask, bot: MediBot) -> None:
    """MediBot's own addresses. Its storage and its limits were made by init_foundation."""
    ctx = ChatContext(bot, app.extensions["medibot_store"])
    for routes in (_page_routes, _chat_routes, _conversation_routes, _profile_routes, _content_routes):
        routes(app, ctx)


def refuse_wide_access(app: Flask) -> None:
    """SEP-4: in production MediBot does not start with a database role that can do more than MediBot needs, for example read
    health records. Without a database it starts: emergencies are answered and /api/ready says what is missing."""
    ext = app.extensions["preventvital"]
    if ext.cfg["ENV_NAME"] != "production":
        return
    try:
        found = data_access.own_problem(ext.db.engine)
    except SQLAlchemyError as exc:
        log.error("the rights of MediBot in the database could not be read (%s)", type(exc).__name__)
        return
    if found and found[0] == "database_access_too_wide":
        raise ConfigError(f"Not started: {found[1]}. See docs/operations/DEPLOYMENT_RUNBOOK.md, section 1")


def create_app(db_path: str | None = None, kb_path: str | None = None, *,
               env: str | None = None, overrides: dict | None = None) -> Flask:
    """`env`: development | testing | production (else MEDIBOT_ENV or PREVENTVITAL_ENV; there is no default)."""
    env = environment(env)
    cfg = load_settings(env, db_path=db_path, overrides=overrides)      # an unsafe configuration stops here
    app = server.new_app(__name__, MEDIBOT, server.load_signing_key(env, MEDIBOT))
    bot = new_bot(app, kb_path)
    init_foundation(app, cfg=cfg)
    server.refuse_without_safety(app)
    refuse_wide_access(app)
    register(app, bot)
    server.common_routes(app, lambda path: {"name": "MediBot", "home": "/"}, rephrasing=llm_adapter.is_enabled)
    app.cli.add_command(group)
    return app


# ------------------------------------------------------------------------------------------------ operator commands
group = AppGroup("medibot", help="MediBot operator commands: flask --app medibot_app medibot <command>")


@group.command("migrate")
def migrate_cmd():
    """Bring the database to the latest schema, and move the chats of an earlier release into it. With MediBot's own role in the
    common database it only looks: PreventVital's `migrate` changes the tables."""
    from preventvital import migrate
    from preventvital.chatmemory.store import move_earlier_file
    from preventvital.ops import head_revision
    ext = current_app.extensions["preventvital"]
    url = ext.cfg["DATABASE_URL"]
    if data_access.may_change_tables(ext.db.engine):
        migrate.upgrade(url)
    elif (found := migrate.current_revision(url)) != head_revision():
        raise click.ClickException(f"The common database is at revision {found}, this program needs {head_revision()}. MediBot's role "
                                   "cannot change tables: run PreventVital's `migrate` first.")
    if moved := move_earlier_file(current_app.extensions["medibot_store"].db):
        click.echo(f"Moved {moved} saved chat(s) from the earlier file into the database.")
    click.echo(f"Database is at revision {migrate.current_revision(url)}.")


@group.command("maintenance")
def maintenance_cmd():
    """End old chats, and delete again what was deleted before a restore. Run it every hour."""
    from preventvital.chatmemory.store import housekeeping
    out = housekeeping(current_app.extensions["medibot_store"].db)
    click.echo(", ".join(f"{k}: {v}" for k, v in out.items()))


@group.command("rotate-encryption")
def rotate_cmd():
    """Encrypt every chat again with the first of MediBot's data keys. Then older keys may be removed."""
    from preventvital.chatmemory.store import reseal_sessions
    from preventvital.core import audit
    saved = current_app.extensions["medibot_store"].db
    n = saved.reseal_all() + reseal_sessions()
    audit.record("security.key_rotation", details={"rotated": n, "scope": "medibot"})
    click.echo(f"Encrypted {n} chat record(s) again. Still on an older key: {saved.not_with_active_key()}")
