"""
Tamper evidence for the audit log (Phase 24).

`seal` closes the range of audit events after the previous seal with HMAC-SHA256 over the previous digest and every
event in order. `verify` recomputes the chain. A changed, removed or inserted event, or a missing seal in the middle,
breaks it. The newest digest is also written to the platform log, so removing the last seals is noticed there.

Limits: this shows that something was changed. It does not prevent it, and a person who holds both the database and
the sealing key could build a new chain.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
from datetime import timedelta

from flask import current_app
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import AuditEvent, AuditSeal
from .db import utcnow

log = logging.getLogger("preventvital.security")
SETTLE = timedelta(minutes=2)      # events are written in short transactions of their own; let them all commit first
FIELDS = ("id", "actor_user_id", "action", "outcome", "target_type", "target_id", "request_id", "ip_hmac", "details")


def _key() -> tuple[bytes, str]:
    material = current_app.extensions["preventvital"].cfg.get("AUDIT_KEY") or current_app.config["SECRET_KEY"]
    key = hmac.new(material.encode(), b"preventvital-audit-seal-v1", hashlib.sha256).digest()
    return key, hashlib.sha256(key).hexdigest()[:16]


def _digest(s: Session, key: bytes, previous: str, after: int, upto: int) -> tuple[str, int]:
    h, n = hmac.new(key, previous.encode(), hashlib.sha256), 0
    q = select(AuditEvent).where(AuditEvent.id > after, AuditEvent.id <= upto).order_by(AuditEvent.id)
    for e in s.scalars(q.execution_options(yield_per=1000)):
        row = {f: getattr(e, f) for f in FIELDS} | {"occurred_at": e.occurred_at.isoformat()}
        h.update(json.dumps(row, sort_keys=True, separators=(",", ":")).encode() + b"\n")
        n += 1
    return h.hexdigest(), n


def seal(s: Session, *, settle: timedelta = SETTLE) -> AuditSeal | None:
    last = s.scalar(select(AuditSeal).order_by(AuditSeal.id.desc()).limit(1).with_for_update())
    after = last.last_event_id if last else 0
    # The first event that is still settling ends the range, whatever its id order.
    recent = s.scalar(select(func.min(AuditEvent.id)).where(AuditEvent.id > after,
                                                            AuditEvent.occurred_at > utcnow() - settle))
    q = select(func.max(AuditEvent.id)).where(AuditEvent.id > after)
    upto = s.scalar(q.where(AuditEvent.id < recent) if recent else q)
    if upto is None:
        return None
    key, key_id = _key()
    digest, n = _digest(s, key, last.digest if last else "", after, upto)
    row = AuditSeal(last_event_id=upto, event_count=n, key_id=key_id, digest=digest)
    s.add(row)
    s.flush()
    log.info("audit seal %s events=%s digest=%s", row.id, n, digest)
    return row


def verify(s: Session) -> dict:
    """{"status": ok | broken | none, "seals", "unverifiable", "first_problem"}. Seals made with another key cannot
    be recomputed; they are counted, and checking continues from their stored digest."""
    key, key_id = _key()
    previous, after, seals, unverifiable, last_id = "", 0, 0, 0, 0
    for row in s.scalars(select(AuditSeal).order_by(AuditSeal.id)).all():
        seals += 1
        if row.key_id != key_id:
            unverifiable += 1
        else:
            digest, n = _digest(s, key, previous, after, row.last_event_id)
            if n != row.event_count or not hmac.compare_digest(digest, row.digest):
                return {"status": "broken", "seals": seals, "unverifiable": unverifiable,
                        "first_problem": {"seal": row.id, "events_after": after, "events_to": row.last_event_id}}
        previous, after, last_id = row.digest, row.last_event_id, row.id
    return {"status": "ok" if seals else "none", "seals": seals, "unverifiable": unverifiable, "last_seal": last_id}
