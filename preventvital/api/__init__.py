"""REST API v1 for accounts, consent, profile, privacy and administration."""
from __future__ import annotations

from flask import Blueprint, current_app, request

from ..core.errors import ApiError
from ..core.security import check_csrf

bp = Blueprint("preventvital_api", __name__, url_prefix="/api/v1")


@bp.before_request
def _csrf():
    check_csrf()


@bp.errorhandler(ApiError)
def _api_error(err: ApiError):
    return err.to_response()


def client_ip() -> str:
    return request.remote_addr or "unknown"


def rate_limit(name: str, key: str) -> None:
    ext = current_app.extensions["preventvital"]
    limit, window = ext.cfg["RATE_LIMITS"][name]
    allowed, retry = ext.limiter.hit(f"{name}:{key}", limit, window)
    if not allowed:
        if ext.limiter.first_block(f"{name}:{key}", window):
            from ..core import audit
            audit.record("security.rate_limited", "denied", details={"kind": name})
        raise ApiError(429, "rate_limited", "Too many attempts. Please wait and try again.",
                       headers={"Retry-After": str(retry)}, retry_after=retry)


from . import admin, auth, me  # noqa: E402,F401  (registers routes)
