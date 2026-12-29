"""REST API v1 for accounts, consent, profile, privacy and administration."""
from __future__ import annotations

from flask import Blueprint, current_app, request

from ..core.errors import ApiError
from ..core.ratelimit import network_key
from ..core.security import check_csrf

bp = Blueprint("preventvital_api", __name__, url_prefix="/api/v1")


@bp.before_request
def _csrf():
    check_csrf()


@bp.errorhandler(ApiError)
def _api_error(err: ApiError):
    return err.to_response()


def client_ip() -> str:
    """The key for limits per visitor: the IPv4 address, or the /64 network of an IPv6 address."""
    return network_key(request.remote_addr)


# Counted in this process only: this public endpoint recognises emergencies, and an emergency answer may not depend on
# the account database (core/ratelimit.py). Nothing here protects an account.
IN_PROCESS = {"knowledge_ask"}


def _limiter(name: str):
    ext = current_app.extensions["preventvital"]
    return ext.chat_limiter if name in IN_PROCESS else ext.limiter


# A question that is not read could be a call for help, so the refusal names the numbers itself.
TOO_MANY_QUESTIONS = ("Too many questions in a short time. Please wait and ask again. This question was not read. "
                      "In an emergency call 112 now. For thoughts of suicide or self-harm call Tele-MANAS 14416.")


def rate_limit(name: str, key: str, message: str = "Too many attempts. Please wait and try again.") -> None:
    limiter = _limiter(name)
    limit, window = current_app.extensions["preventvital"].cfg["RATE_LIMITS"][name]
    allowed, retry = limiter.hit(f"{name}:{key}", limit, window)
    if not allowed:
        first = limiter.first_block(f"{name}:{key}", window)
        if first:
            from ..core import audit
            audit.record("security.rate_limited", "denied", details={"kind": name})
        err = ApiError(429, "rate_limited", message, headers={"Retry-After": str(retry)}, retry_after=retry)
        err.first_in_window = first
        raise err


def forget_limits(key: str, *names: str) -> None:
    """After a success, for limits that count failures in a row."""
    for name in names:
        _limiter(name).reset(f"{name}:{key}")


from . import admin, auth, me, second_factor  # noqa: E402,F401  (registers routes)
