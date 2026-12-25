"""POST /api/v1/me/export {"password"}: the file for the person it is about."""
from __future__ import annotations

from flask import current_app, jsonify

from ..api import bp, rate_limit
from ..core import audit
from ..core.authz import login_required, require_user
from ..core.db import get_session
from ..core.errors import ApiError, json_body, require_str
from . import service


@bp.post("/me/export")
@login_required
def export_my_data():
    """Everything about this person in one file. Asks for the password, because it is everything at once."""
    user = require_user()
    rate_limit("reauth_account", user.id)
    data = json_body({"password"}, {"password"})
    if not current_app.extensions["preventvital"].passwords.verify(user.password_hash, require_str(data, "password", 1024)):
        audit.record("account.export", "failure", actor_user_id=user.id, details={"reason": "bad_password"})
        raise ApiError(403, "reauthentication_failed", "Your password is not correct.")
    s = get_session()
    out = service.collect(s, current_app.extensions["preventvital"].cfg, user)
    s.rollback()
    audit.record("account.export", actor_user_id=user.id, target_type="user", target_id=user.id)
    resp = jsonify(out)
    resp.headers["Content-Disposition"] = 'attachment; filename="preventvital-my-data.json"'
    resp.headers["Cache-Control"] = "no-store"
    return resp
