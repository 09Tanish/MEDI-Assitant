"""
VITA conversation memory (Phase 10).

* Stored only while the user holds `conversation_memory` consent (which itself requires `health_data_storage`).
  Without it VITA still answers, but nothing is kept on the server: the page holds the transcript until it closes.
* Encrypted at rest (title and every message). Owner-scoped: every read filters by the signed-in user's id, and a
  conversation that is not the caller's is reported as not found.
* Retention: deleted `VITA_CONVERSATION_RETENTION_DAYS` after the last message (expired rows are purged whenever the
  user's conversations are read or written). The user can delete one conversation or all of them at any time.
* Withdrawing `conversation_memory` (or `health_data_storage`, which withdraws it) deletes every conversation.
  Account erasure deletes them too.
* Conversations are never added to the medical knowledge index and are never used as retrieval sources.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..consent import service as consent
from ..core.db import delete_rows, utcnow
from ..core.errors import ApiError
from ..privacy import ledger
from ..privacy.erasure import on_account_erasure
from .models import VitaConversation, VitaMessage

PURPOSE = "conversation_memory"
TITLE_MAX = 80


def memory_allowed(s: Session, user_id: str) -> bool:
    """New storage only: reading, exporting and deleting what is stored never asks this."""
    from flask import current_app

    from ..assurance import access
    if access.capability_problem(s, current_app.extensions["preventvital"].cfg, access.MEMORY):
        return False
    return consent.has_consent(s, user_id, PURPOSE) and consent.has_consent(s, user_id, "health_data_storage")


def _require(s: Session, user_id: str) -> None:
    if not memory_allowed(s, user_id):
        raise ApiError(409, "memory_consent_required", "Saving conversations needs your consent to conversation "
                       "memory. VITA still answers without it; nothing is stored.")


def _retention(cfg: dict) -> timedelta:
    return timedelta(days=int(cfg["VITA_CONVERSATION_RETENTION_DAYS"]))


def purge_expired(s: Session, user_id: str | None = None) -> int:
    q = select(VitaConversation.id).where(VitaConversation.expires_at <= utcnow())
    if user_id:
        q = q.where(VitaConversation.user_id == user_id)
    ids = list(s.scalars(q))
    if ids:
        s.execute(delete(VitaMessage).where(VitaMessage.conversation_id.in_(ids)))
        s.execute(delete(VitaConversation).where(VitaConversation.id.in_(ids)))
    return len(ids)


def title_from(text: str) -> str:
    t = " ".join((text or "").split())
    return (t[: TITLE_MAX - 1] + "…") if len(t) > TITLE_MAX else (t or "New conversation")


def create(s: Session, cfg: dict, user_id: str, title: str | None = None) -> VitaConversation:
    _require(s, user_id)
    now = utcnow()
    conv = VitaConversation(user_id=user_id, title=title_from(title or ""), created_at=now, updated_at=now,
                            expires_at=now + _retention(cfg))
    s.add(conv)
    s.flush()
    return conv


def get(s: Session, user_id: str, conv_id: str) -> VitaConversation:
    conv = s.get(VitaConversation, conv_id) if isinstance(conv_id, str) and len(conv_id) <= 32 else None
    if conv is None or conv.user_id != user_id or conv.expires_at <= utcnow():
        raise ApiError(404, "not_found", "Conversation not found.")
    return conv


def list_for(s: Session, user_id: str) -> list[dict]:
    purge_expired(s, user_id)
    counts = dict(s.execute(select(VitaMessage.conversation_id, func.count()).where(VitaMessage.user_id == user_id)
                            .group_by(VitaMessage.conversation_id)).all())
    rows = s.scalars(select(VitaConversation).where(VitaConversation.user_id == user_id)
                     .order_by(VitaConversation.updated_at.desc()))
    return [conversation_json(c, counts.get(c.id, 0)) for c in rows]


def conversation_json(c: VitaConversation, n: int | None = None) -> dict:
    out: dict[str, Any] = {"id": c.id, "title": c.title, "created_at": c.created_at.isoformat(), "updated_at": c.updated_at.isoformat(),
           "expires_at": c.expires_at.isoformat()}
    if n is not None:
        out["message_count"] = n
    return out


def messages(s: Session, user_id: str, conv_id: str) -> list[dict]:
    conv = get(s, user_id, conv_id)
    rows = s.scalars(select(VitaMessage).where(VitaMessage.conversation_id == conv.id,
                                               VitaMessage.user_id == user_id)
                     .order_by(VitaMessage.created_at, VitaMessage.id))
    return [{"id": m.id, "role": m.role, "created_at": m.created_at.isoformat(), **m.content} for m in rows]


def append(s: Session, cfg: dict, user_id: str, conv: VitaConversation, question: str, response: dict) -> None:
    _require(s, user_id)
    now = utcnow()
    s.add(VitaMessage(user_id=user_id, conversation_id=conv.id, role="user", content={"text": question},
                      created_at=now))
    s.add(VitaMessage(user_id=user_id, conversation_id=conv.id, role="assistant", content={"response": response},
                      created_at=now + timedelta(microseconds=1)))
    conv.updated_at = now
    conv.expires_at = now + _retention(cfg)


def rename(s: Session, user_id: str, conv_id: str, title: str) -> VitaConversation:
    conv = get(s, user_id, conv_id)
    if not isinstance(title, str) or not title.strip():
        raise ApiError(400, "invalid_field", "Please give a title.", fields=["title"])
    conv.title = title_from(title)
    return conv


def delete_one(s: Session, user_id: str, conv_id: str) -> None:
    conv = get(s, user_id, conv_id)
    s.execute(delete(VitaMessage).where(VitaMessage.conversation_id == conv.id))
    s.delete(conv)
    ledger.record_after_commit(s, "vita", [conv.id])


def delete_all(s: Session, user_id: str) -> int:
    ids = list(s.scalars(select(VitaConversation.id).where(VitaConversation.user_id == user_id)))
    s.execute(delete(VitaMessage).where(VitaMessage.user_id == user_id))
    s.execute(delete(VitaConversation).where(VitaConversation.user_id == user_id))
    ledger.record_after_commit(s, "vita", ids)
    return len(ids)


def reapply_deletions(s: Session) -> int:
    """After a backup was restored: delete again what was deleted after the backup was made (privacy/ledger.py)."""
    gone, n = ledger.ids("vita"), 0
    for i in range(0, len(gone), 500):
        part = gone[i:i + 500]
        s.execute(delete(VitaMessage).where(VitaMessage.conversation_id.in_(part)))
        n += delete_rows(s, delete(VitaConversation).where(VitaConversation.id.in_(part)))
    return n


@consent.on_withdraw(PURPOSE)
def _on_withdraw(s: Session, user_id: str) -> dict:
    n = delete_all(s, user_id)
    return {"vita_conversations": n} if n else {}


@on_account_erasure
def _on_erasure(s: Session, user_id: str) -> dict:
    n = delete_all(s, user_id)
    return {"vita_conversations": n} if n else {}
