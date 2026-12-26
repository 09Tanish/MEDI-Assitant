"""
No more requests at once than the database connections can carry (Phase 17, DR-04; known limitation 171).

A request holds its own connection and needs a second one for a moment (request limits, audit log). When every connection was
held by a request that waited for its second one, all of them stood still for 30 seconds and then failed. So a request first
takes a place, and there are only half as many places as connections. Whoever finds no place within a short time gets "please
try again". The two chats that recognise emergencies have places of their own and are never sent away.
"""
from __future__ import annotations

import logging
import threading

from flask import Flask, g, jsonify, request

log = logging.getLogger("preventvital.ops")
PLACES, CHAT_PLACES, RESERVE = 7, 2, 2                # RESERVE: readiness, account mail, looking at the numbers
CONNECTIONS = 2 * (PLACES + CHAT_PLACES) + RESERVE    # the pool of core/db.py
WAIT_SECONDS = 10
CHATS = ("chat", "symptom_check", "preventvital_api.vita_message", "preventvital_api.knowledge_ask")
WITHOUT = ("health", "ready", "_metrics")
BUSY = "The service is busy. Nothing was changed. Please try again in a moment. If this is an emergency, call 112 now."


def init_admission(app: Flask) -> None:
    places, chats = threading.BoundedSemaphore(PLACES), threading.BoundedSemaphore(CHAT_PLACES)

    @app.before_request
    def _take_a_place():
        if not request.path.startswith("/api/") or request.endpoint in WITHOUT:
            return None
        chat = request.endpoint in CHATS
        room = chats if chat else places
        if room.acquire(timeout=WAIT_SECONDS):
            g.pv_place = room
        elif not chat:
            log.warning("no place for a request within %s seconds: %s", WAIT_SECONDS, request.endpoint)
            resp = jsonify({"error": BUSY, "code": "busy"})
            resp.status_code = 503
            resp.headers["Retry-After"], resp.headers["Cache-Control"] = "5", "no-store"
            return resp
        return None

    @app.teardown_request
    def _give_it_back(_exc):
        room = g.pop("pv_place", None)
        if room is not None:
            room.release()
