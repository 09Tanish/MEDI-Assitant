"""
Security audit logging.

Rules:
* Events are written in their OWN transaction, so a failed login or a denied
  request is recorded even when the main request rolls back. Record success
  events AFTER the business transaction commits.
* `details` takes only allow-listed, non-health keys. Health values, emails,
  passwords and tokens never enter the audit log.
* The client IP is stored as an HMAC (keyed with the app secret), so repeat
  sources can be correlated without keeping raw IP addresses.
"""
from __future__ import annotations

import hashlib
import hmac
import logging

from flask import current_app, g, has_request_context, request

from .models import AuditEvent
from .db import independent_session

log = logging.getLogger(__name__)

ALLOWED_DETAIL_KEYS = {
    "reason", "role", "purpose", "notice_version", "fields", "count", "scope", "status",
    "method", "path", "required_roles", "erased", "withdrawn_purposes", "rotated",
    "error_code", "pages", "ocr_pages", "observations", "warning_count", "confirmed", "excluded",
    "content_type", "size_bytes", "missing_consents", "outcome", "version", "decision", "rule_id", "kind",
    "formula_id", "mode", "capability", "gate", "application",
}


def ip_hmac(ip: str | None) -> str | None:
    if not ip:
        return None
    key = current_app.config["SECRET_KEY"].encode()
    return hmac.new(key, ip.encode(), hashlib.sha256).hexdigest()


def _clean(details: dict | None) -> dict | None:
    if not details:
        return None
    out = {}
    for k, v in details.items():
        if k not in ALLOWED_DETAIL_KEYS:
            continue
        if isinstance(v, (list, tuple, set)):
            v = sorted(str(x)[:64] for x in v)[:50]
        elif isinstance(v, dict):
            v = {str(a)[:64]: b for a, b in v.items() if isinstance(b, (int, bool))}
        elif not isinstance(v, (int, bool)) and v is not None:
            v = str(v)[:120]
        out[k] = v
    return out or None


def record(action: str, outcome: str = "success", *, actor_user_id: str | None = None,
           target_type: str | None = None, target_id: str | None = None, details: dict | None = None) -> None:
    event = AuditEvent(
        action=action, outcome=outcome, actor_user_id=actor_user_id,
        target_type=target_type, target_id=str(target_id)[:64] if target_id else None,
        details=_clean(details),
    )
    if has_request_context():
        event.request_id = getattr(g, "request_id", None)
        event.ip_hmac = ip_hmac(request.remote_addr)
    try:
        with independent_session() as s:
            s.add(event)
    except Exception:  # noqa: BLE001 - auditing must never take the request down silently
        log.exception("Failed to write audit event %s", action)
        raise
