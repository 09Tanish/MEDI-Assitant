"""
HTTP hardening: request ids, security headers, HTTPS enforcement and CSRF.

CSRF: the new /api/v1 endpoints use cookie sessions, so every state-changing
request must carry an `X-CSRF-Token` header equal to the per-session token
from GET /api/v1/auth/csrf (synchronizer-token pattern), and any `Origin`
header must match this host. The legacy anonymous MediBot endpoints keep
their existing behaviour (SameSite=Lax cookies, JSON-only bodies).
"""
from __future__ import annotations

import hmac
import posixpath
import secrets
import uuid
from urllib.parse import urlsplit

from flask import Flask, g, redirect, request, session
from werkzeug.middleware.proxy_fix import ProxyFix

from .errors import ApiError

CSRF_SESSION_KEY = "pv_csrf"
CSRF_HEADER = "X-CSRF-Token"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
       "connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")


def static_file(path: str) -> str | None:
    """The name of the file below static/ that an address leads to, as Flask finds it: `app/../illustrations/x` is
    `illustrations/x`. None for every other address. A rule about files has to look at this name, not at the address."""
    return posixpath.normpath(path.removeprefix("/static/")) if path.startswith("/static/") else None


def csrf_token() -> str:
    token = session.get(CSRF_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return token


def rotate_csrf_token() -> str:
    session.pop(CSRF_SESSION_KEY, None)
    return csrf_token()


def check_csrf() -> None:
    if request.method in SAFE_METHODS:
        return
    origin = request.headers.get("Origin")
    if origin and urlsplit(origin).netloc != request.host:
        raise ApiError(403, "bad_origin", "Cross-origin request rejected.")
    expected = session.get(CSRF_SESSION_KEY)
    supplied = request.headers.get(CSRF_HEADER, "")
    if not expected or not hmac.compare_digest(expected, supplied):
        raise ApiError(403, "csrf_failed", "Missing or invalid CSRF token. Fetch one from /api/v1/auth/csrf.")


def init_security(app: Flask, cfg: dict) -> None:
    if cfg["TRUSTED_PROXY_COUNT"] > 0:
        n = cfg["TRUSTED_PROXY_COUNT"]
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=n, x_proto=n, x_host=n)
    if cfg["ENV_NAME"] == "production":
        # The __Host- prefix makes browsers refuse a session cookie that came over plain HTTP or from a sibling domain.
        app.config.update(SESSION_COOKIE_SECURE=True, SESSION_COOKIE_NAME="__Host-" + app.config["SESSION_COOKIE_NAME"], SESSION_COOKIE_PATH="/",
                          SESSION_COOKIE_DOMAIN=None, PREFERRED_URL_SCHEME="https")

    @app.before_request
    def _request_id_and_https():
        g.request_id = uuid.uuid4().hex
        if cfg["FORCE_HTTPS"] and not request.is_secure and request.path not in ("/api/health", "/api/ready"):
            return redirect(request.url.replace("http://", "https://", 1), code=308)
        return None

    @app.after_request
    def _security_headers(resp):
        h = resp.headers
        h.setdefault("Content-Security-Policy", CSP)
        h.setdefault("X-Frame-Options", "DENY")
        h.setdefault("X-Content-Type-Options", "nosniff")
        h.setdefault("Referrer-Policy", "no-referrer")
        h.setdefault("Permissions-Policy", "camera=(), geolocation=(), payment=(), microphone=(self)")
        h.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        if getattr(g, "request_id", None):
            h.setdefault("X-Request-ID", g.request_id)
        if cfg["HSTS_SECONDS"] and request.is_secure:
            h.setdefault("Strict-Transport-Security", f"max-age={cfg['HSTS_SECONDS']}; includeSubDomains")
        if request.path.startswith("/api/v1/"):
            h["Cache-Control"] = "no-store"
        return resp
