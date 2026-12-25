"""
Protection for the original anonymous chatbot (Phase 24, finding S13-8). Its routes and answers are unchanged.

* Requests that do work are limited per client address. The refusal always names 112, and a message in which the
  existing emergency detector finds an emergency is never refused: emergency handling comes before rate limiting.
  This limit stays in process memory, so that a chat never waits for the account database (core/ratelimit.py).
* Chats that a visitor chose to save are encrypted at rest with the same keys as health data. Chats saved before
  this release stay readable and are encrypted by `rotate-encryption`.
"""
from __future__ import annotations

import logging

from flask import Flask, jsonify, request

from ..core.crypto import PREFIX, EncryptionError, get_keyring
from ..core.ratelimit import network_key

log = logging.getLogger(__name__)
UNREADABLE = "[This saved text can no longer be opened.]"


class ChatCodec:
    @staticmethod
    def seal(text: str) -> str:
        return get_keyring().encrypt(text)

    @staticmethod
    def unseal(text: str) -> str:
        if not text.startswith(PREFIX):
            return text                     # saved before Phase 24
        try:
            return get_keyring().decrypt(text)
        except EncryptionError:
            log.error("a saved anonymous chat could not be decrypted")
            return UNREADABLE


def _is_emergency(app: Flask) -> bool:
    if request.path != "/api/chat":
        return False
    message = (request.get_json(silent=True) or {}).get("message")
    if not isinstance(message, str) or len(message) > 2000:
        return False
    from ..knowledge import safety
    bot = app.extensions["medibot"]
    return bool(bot.emergency.detect(message).is_emergency or safety.precheck(bot, message).status == "emergency")


def init_anonymous_protection(app: Flask, cfg: dict) -> None:
    from ..chatmemory.store import SharedSessionStore
    store = app.extensions["medibot_store"] = SharedSessionStore(app.extensions["preventvital"].db, ChatCodec())

    def may_save() -> bool | None:
        """Lasting storage of chats is a capability of its own, behind release gates in production (RB-3)."""
        from ..assurance import access
        try:
            with app.extensions["preventvital"].db.session_factory() as s:
                return access.capability_problem(s, cfg, access.MEMORY) is None
        except Exception as exc:  # noqa: BLE001 - never stop an answer because it cannot be saved
            log.error("the release state of saved chats could not be read (%s): not saved", type(exc).__name__)
            return None
    store.may_save = may_save

    @app.before_request
    def _limit_anonymous_writes():
        path = request.path
        if request.method in ("GET", "HEAD", "OPTIONS") or not path.startswith("/api/") or path.startswith("/api/v1/"):
            return None
        ext = app.extensions["preventvital"]
        limit, window = ext.cfg["RATE_LIMITS"]["medibot_write"]
        key = f"medibot_write:{network_key(request.remote_addr)}"
        allowed, retry = ext.chat_limiter.hit(key, limit, window)
        if allowed or _is_emergency(app):
            return None
        if ext.chat_limiter.first_block(key, window):
            from ..core import audit
            audit.record("security.rate_limited", "denied", details={"kind": "medibot_write"})
        resp = jsonify({"error": "Too many messages. Please wait a moment and try again. If this is an emergency, "
                                 "call 112 now.", "code": "rate_limited"})
        resp.status_code = 429
        resp.headers["Retry-After"] = str(retry)
        return resp
