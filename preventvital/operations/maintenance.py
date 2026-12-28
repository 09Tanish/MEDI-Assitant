"""
Regular housekeeping in one command (Phase 24): `flask preventvital maintenance`, run every hour (deploy/supervise.py).

Each step has its own transaction and a failing step does not stop the others. Every step can safely run twice.
"""
from __future__ import annotations

import logging
import time
from datetime import timedelta

from flask import current_app
from sqlalchemy import delete, or_

from ..core.models import AuthSession, PasswordResetToken
from ..core import audit, audit_seal, recovery
from ..core.db import independent_session, only_one, utcnow
from . import security_monitor

log = logging.getLogger("preventvital.security")
EVENT = "security.alert"


def _deletions(s, cfg):
    from sqlalchemy import event

    from ..privacy import erasure
    done = []
    for req in erasure.due_requests(s):
        erasure.execute_deletion(s, req)
        done.append((req.user_id, req.id, req.summary))

    def _audit(_s):      # only after the erasure has committed
        for user_id, req_id, summary in done:
            audit.record("account.erased", actor_user_id=user_id, target_type="data_deletion_request",
                         target_id=req_id, details={"erased": summary})
    event.listen(s, "after_commit", _audit, once=True)
    return len(done)


def _reapply(s, cfg):
    from ..privacy import erasure
    return erasure.reapply_ledger(s)


def _vita(s, cfg):
    from ..vita.conversations import purge_expired
    return purge_expired(s)


def _auth_records(s, cfg):
    cutoff = utcnow() - timedelta(days=cfg["AUTH_RECORD_RETENTION_DAYS"])
    n = s.execute(delete(AuthSession).where(or_(AuthSession.expires_at < cutoff,
                                                AuthSession.revoked_at < cutoff))).rowcount
    return n + s.execute(delete(PasswordResetToken).where(PasswordResetToken.expires_at < cutoff)).rowcount


def _rate_limits(s, cfg):
    limiter, total = current_app.extensions["preventvital"].limiter, 0
    while (n := limiter.sweep()) > 0:
        total += n
    return total


def _saved_chats(s, cfg):
    from ..chatmemory.store import saved_chats
    return saved_chats().purge_older_than(time.time() - cfg["MEDIBOT_SAVED_CHAT_DAYS"] * 86400)


def _chat_sessions(s, cfg):
    from ..chatmemory.store import purge_expired_sessions
    return purge_expired_sessions(s)


def _deleted_again(s, cfg):
    from ..chatmemory.store import reapply_deletions
    from ..vita.conversations import reapply_deletions as vita_deletions
    return reapply_deletions(s) + vita_deletions(s)


def _withdrawn_again(s, cfg):
    from ..privacy import ledger
    return ledger.reapply(s, ("consent", "pilot"))


def _items_again(s, cfg):
    from ..privacy import ledger
    return ledger.reapply(s, [k for k in ledger.KINDS[ledger.KINDS.index("pilot") + 1:] if k not in ledger.SECURITY])


def _sign_in_again(s, cfg):
    from ..privacy import ledger
    return ledger.reapply(s, ledger.SECURITY)


def _ledger_seen(s, cfg):
    from ..privacy import ledger
    if recovery.open_lock(s) is None:       # in a restored database the list may be the old one of the backup
        n = ledger.in_step(s)
        ledger.note_seen(s)
        return n
    return 0


def _old_database(s, cfg):
    return int(recovery.detect(s, cfg))


def _seal(s, cfg):
    row = audit_seal.seal(s)
    return row.event_count if row else 0


def _seal_copies(s, cfg):
    return audit_seal.copy_new(s, cfg)


# The look at the age of the database comes before anything that writes new seals.
STEPS = (("older_database_locked", _old_database), ("accounts_erased", _deletions), ("erased_again_after_restore", _reapply),
         ("vita_conversations", _vita), ("ended_sessions", _auth_records), ("saved_chats", _saved_chats),
         ("chat_sessions", _chat_sessions), ("conversations_deleted_again_after_restore", _deleted_again),
         ("consents_withdrawn_again_after_restore", _withdrawn_again), ("items_deleted_again_after_restore", _items_again),
         ("old_sign_in_data_removed_after_restore", _sign_in_again),
         ("rate_limits", _rate_limits),
         ("audit_events_sealed", _seal), ("audit_seals_copied", _seal_copies), ("ledger_seen", _ledger_seen))

STEP = dict(STEPS)


def run() -> dict:
    ext = current_app.extensions["preventvital"]
    with only_one(ext.db.engine, "maintenance") as mine:
        if not mine:
            log.info("maintenance is already running on another instance")
            return {"counts": {}, "failed": [], "alerts": [], "skipped": "running_elsewhere"}
        return _run(ext)


def _run(ext) -> dict:
    counts, failed = {}, []
    for name, step in STEPS:
        try:
            with independent_session() as s:
                counts[name] = step(s, ext.cfg)
        except Exception as exc:  # noqa: BLE001 - reported below; the other steps must still run
            log.error("%s maintenance_step_failed %s %s", EVENT, name, type(exc).__name__)
            failed.append(name)
    audit.record("ops.maintenance", "failure" if failed else "success", details={"erased": counts, "fields": failed})
    with independent_session() as s:
        alerts = security_monitor.status(s, ext)["alerts"]
    if failed:
        alerts.append({"severity": "error", "code": "maintenance_failed", "message": "A maintenance step failed."})
    for a in alerts:
        (log.error if a["severity"] == "error" else log.warning)("%s %s", EVENT, a["code"])
    return {"counts": counts, "failed": failed, "alerts": alerts}
