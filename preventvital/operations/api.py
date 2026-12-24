"""Routes for the people who run the service. Counts and states only, never a person or a record."""
from __future__ import annotations

from flask import current_app, jsonify

from ..api import bp
from ..core import audit
from ..core.authz import require_user, roles_required
from ..core.db import get_session
from ..core.models import ROLE_ADMIN
from . import security_monitor


@bp.get("/admin/security/status")
@roles_required(ROLE_ADMIN)
def security_status():
    admin = require_user()
    out = security_monitor.status(get_session(), current_app.extensions["preventvital"])
    audit.record("admin.security.status", actor_user_id=admin.id)
    return jsonify(out)
