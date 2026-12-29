"""
VITA API (Phase 10). Every route needs a signed-in user and acts only on that user's data. The anonymous MediBot
chatbot (/api/chat) and the public knowledge Q&A (/api/v1/knowledge/ask) are unchanged.

GET    /api/v1/vita/status                       consents, generation policy, suggestions, personal availability
GET    /api/v1/vita/context                      the context panel (own records VITA could use; what is missing)
GET    /api/v1/vita/tools                        Phase 11: the tool registry and which tools are authorised for the
                                                 caller right now (reads no health data)
POST   /api/v1/vita/messages                     {"message", "conversation_id"?, "use_personal_context"?: bool}
GET    /api/v1/vita/conversations                list (conversation_memory consent)
POST   /api/v1/vita/conversations                new conversation {"title"?}
DELETE /api/v1/vita/conversations                delete all of the caller's conversations
GET    /api/v1/vita/conversations/<id>           messages
PATCH  /api/v1/vita/conversations/<id>           rename {"title"}
DELETE /api/v1/vita/conversations/<id>           delete

Message text is never logged or audited; audit events carry only the mode and whether anything was stored.
"""

from __future__ import annotations

import logging

from flask import current_app, jsonify

from ..api import TOO_MANY_QUESTIONS, bp, rate_limit
from ..knowledge.content_policy import stored_vita_messages
from ..consent import service as consent
from ..core import audit
from ..core.authz import require_user
from ..core.db import get_session, transaction
from ..core.errors import ApiError, json_body
from ..core.paging import Page
from ..knowledge.service import get_service
from . import context as vctx
from . import conversations as conv
from . import generation, orchestrator, tools
from .states import answer_state
from . import service as vita

log = logging.getLogger(__name__)


def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


def _user():
    user = require_user()
    rate_limit("vita", user.id, TOO_MANY_QUESTIONS)
    return user


@bp.get("/vita/status")
def vita_status():
    user = _user()
    s = get_session()
    try:
        why = vita.personal_permission(s, _cfg(), user.id, True)
        return jsonify({
            "personal": {"available": why is None, "reason": why,
                         "message": None if why is None else vita._permission_text(why)},
            "memory": {"available": conv.memory_allowed(s, user.id),
                       "retention_days": int(_cfg()["VITA_CONVERSATION_RETENTION_DAYS"])},
            "consents": {p: consent.has_consent(s, user.id, p) for p in vctx.CONSENTS},
            "generation": generation.public_status(_cfg()),
            "assistant": orchestrator.public_status(_cfg()),
            "sources": get_service().source_status(s),
            "suggestions": vita.suggestions(s, _cfg(), user.id), "emergency": vita.EMERGENCY, "disclaimer": vita.DISCLAIMER,
        })
    finally:
        s.rollback()


@bp.get("/vita/context")
def vita_context():
    user = _user()
    with transaction() as s:
        out = vctx.panel(s, _cfg(), user.id)
    audit.record("vita.context.view", actor_user_id=user.id, target_type="vita_context",
                 details={"status": out["status"]})
    return jsonify(out)


@bp.get("/vita/tools")
def vita_tools():
    user = _user()
    s = get_session()
    try:
        ctx = tools.ToolContext(s=s, cfg=_cfg(), user_id=user.id)
        return jsonify({"schema_version": tools.SCHEMA_VERSION, "tools": tools.catalogue_json(ctx),
                        "note": "VITA reads only your own records, only with your consent, and only through these "
                                "tools. Each use is checked on the server and recorded in the audit log without "
                                "the values."})
    finally:
        s.rollback()


@bp.post("/vita/messages")
def vita_message():
    user = _user()
    data = json_body({"message", "conversation_id", "use_personal_context"}, {"message"})
    text = data.get("message")
    if not isinstance(text, str) or not text.strip():
        raise ApiError(400, "invalid_field", "Please type a message.", fields=["message"])
    if len(text) > int(_cfg()["VITA_MAX_MESSAGE_CHARS"]):
        raise ApiError(400, "message_too_long", "Please keep the message under 1000 characters.")
    use_personal = data.get("use_personal_context", True)
    if not isinstance(use_personal, bool):
        raise ApiError(400, "invalid_field", "use_personal_context must be true or false.",
                       fields=["use_personal_context"])
    conv_id = data.get("conversation_id")
    if conv_id is not None and not isinstance(conv_id, str):
        raise ApiError(400, "invalid_field", "Invalid conversation.", fields=["conversation_id"])
    try:
        with transaction() as s:
            c = conv.get(s, user.id, conv_id) if conv_id else None  # 404 before any work for another user's id
            result = orchestrator.respond(get_service(), s, _cfg(), current_app.extensions["medical_safety"], user.id,
                                          text, use_personal=use_personal)
            stored, conversation = False, None
            if conv.memory_allowed(s, user.id):
                c = c or conv.create(s, _cfg(), user.id, text)
                conv.append(s, _cfg(), user.id, c, text, result)
                stored, conversation = True, conv.conversation_json(c)
            result["stored"] = stored
            result["conversation"] = conversation
            if not stored:
                result["storage_note"] = ("Not saved: conversation memory is off. This conversation stays on this "
                                          "page only.")
    except ApiError:
        raise
    except Exception as exc:  # noqa: BLE001 - never the message text in logs
        log.error("VITA response failed: %s", type(exc).__name__)
        raise ApiError(503, "vita_unavailable", "VITA is unavailable right now. In an emergency call 112.") from exc
    audit.record("vita.message", actor_user_id=user.id, target_type="vita_conversation",
                 target_id=conversation["id"] if conversation else None,
                 details={"mode": result["mode"], "status": result["status"], "outcome": "stored" if stored
                          else "not_stored"})
    return jsonify(result)


@bp.get("/vita/conversations")
def vita_conversations():
    user, page = _user(), Page.asked_for()
    with transaction() as s:
        allowed = conv.memory_allowed(s, user.id)
        rows = page.cut(conv.list_for(s, user.id) if allowed else [])
    return jsonify({"memory_enabled": allowed, "conversations": rows, **page.info()})


@bp.post("/vita/conversations")
def vita_new_conversation():
    user = _user()
    data = json_body({"title"}, set())
    with transaction() as s:
        c = conv.create(s, _cfg(), user.id, data.get("title") if isinstance(data.get("title"), str) else None)
        out = conv.conversation_json(c, 0)
    audit.record("vita.conversation.create", actor_user_id=user.id, target_type="vita_conversation",
                 target_id=out["id"])
    return jsonify(out), 201


@bp.delete("/vita/conversations")
def vita_delete_all():
    user = _user()
    with transaction() as s:
        n = conv.delete_all(s, user.id)
    audit.record("vita.conversation.delete_all", actor_user_id=user.id, target_type="vita_conversation",
                 details={"count": n})
    return jsonify({"deleted": n})


@bp.get("/vita/conversations/<conv_id>")
def vita_conversation(conv_id: str):
    user = _user()
    with transaction() as s:
        c = conv.get(s, user.id, conv_id)
        out = {**conv.conversation_json(c), "messages": stored_vita_messages(
            s, _cfg(), current_app.extensions["medical_safety"], conv.messages(s, user.id, conv_id))}
    for m in out["messages"]:  # answers saved before UX-06 get their state now; a withheld one is named as it is shown
        r = m.get("response")
        if isinstance(r, dict) and ("answer_state" not in r or r.get("status") == "content_withheld"):
            m["response"] = {**r, "answer_state": answer_state(r)}
    return jsonify(out)


@bp.patch("/vita/conversations/<conv_id>")
def vita_rename(conv_id: str):
    user = _user()
    data = json_body({"title"}, {"title"})
    with transaction() as s:
        out = conv.conversation_json(conv.rename(s, user.id, conv_id, data.get("title")))
    return jsonify(out)


@bp.delete("/vita/conversations/<conv_id>")
def vita_delete(conv_id: str):
    user = _user()
    with transaction() as s:
        conv.delete_one(s, user.id, conv_id)
    audit.record("vita.conversation.delete", actor_user_id=user.id, target_type="vita_conversation",
                 target_id=conv_id)
    return jsonify({"deleted": 1})
