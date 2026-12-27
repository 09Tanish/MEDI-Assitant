"""
Shared conversation memory of the original MediBot (audit findings AUD-01-011 and AUD-07-003).

It offers the operations of `chatbot.storage.SessionStore`, so the chat itself is unchanged, and keeps the content in the
application database: a conversation continues after a restart and on another instance.

* What a visitor has not chosen to save still ends six hours after the last use and is not part of a backup.
* A deletion removes the rows at once. An answer that was being written at that moment is not stored any more, so a deleted
  conversation cannot come back; `privacy.ledger` keeps it deleted after a backup is restored.
* The chat never depends on the database: while it cannot be reached, a session is kept in the memory of this process, as
  before, and emergencies are answered. A deletion or a change of the save setting is then refused (503), never pretended.
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import sqlite3
import time
import uuid
from collections.abc import Callable
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from flask import current_app
from sqlalchemy import delete, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from chatbot import storage

from ..core.crypto import EncryptionError, get_keyring
from ..core.db import Database, delete_rows, utcnow
from ..privacy import ledger
from .models import ENCRYPTED_COLUMNS, ChatSession, ChatSessionConversation, SavedConversation, SavedMessage

log = logging.getLogger(__name__)
TTL = timedelta(seconds=storage.SESSION_TTL_SECONDS)
RENEW_AFTER = timedelta(minutes=10)         # reading alone writes to the database at most this often
RETRY_DATABASE_AFTER = 15.0                 # seconds in which a failed database is not asked again


class SavedChats:
    """Chats that a visitor chose to save: the interface of `chatbot.storage.Database` on the application database."""

    def __init__(self, db: Database, codec) -> None:
        self.db, self.codec = db, codec

    @contextmanager
    def _begin(self, s: Session | None):
        if s is not None:
            yield s
            return
        with self.db.session_factory.begin() as own:
            yield own

    def _seal_refs(self, refs: dict | None) -> str | None:
        return None if refs is None else self.codec.seal(json.dumps(refs, sort_keys=True))

    def _open_refs(self, stored: str | None) -> dict | None:
        try:
            refs = json.loads(self.codec.unseal(stored)) if stored else None
        except ValueError:
            return None                     # unreadable: treated as unknown, never as released
        return refs if isinstance(refs, dict) else None

    def save_conversation(self, owner: str, conv: dict, s: Session | None = None) -> None:
        with self._begin(s) as t:
            row = t.get(SavedConversation, conv["id"])
            if row is None:
                t.add(SavedConversation(id=conv["id"], owner=owner, title=self.codec.seal(conv["title"]),
                                        created_at=conv["created_at"], updated_at=conv["updated_at"]))
                t.flush()
            else:
                row.title, row.updated_at = self.codec.seal(conv["title"]), conv["updated_at"]
                t.execute(delete(SavedMessage).where(SavedMessage.conversation_id == conv["id"]))
            for m in conv["messages"]:
                t.add(SavedMessage(conversation_id=conv["id"], role=m["role"], content=self.codec.seal(m["text"]),
                                   created_at=m["ts"], refs=self._seal_refs(m.get("refs"))))

    def _json(self, s: Session, row: SavedConversation) -> dict:
        rows = s.scalars(select(SavedMessage).where(SavedMessage.conversation_id == row.id).order_by(SavedMessage.id))
        return {"id": row.id, "title": self.codec.unseal(row.title), "created_at": row.created_at,
                "updated_at": row.updated_at, "state": {"symptoms": [], "last_topic": None}, "messages": [
                    {"role": m.role, "text": self.codec.unseal(m.content), "ts": m.created_at, "response": None,
                     "refs": self._open_refs(m.refs)} for m in rows]}

    def load_conversations(self, owner: str) -> list[dict]:
        with self.db.session_factory() as s:
            return [self._json(s, r) for r in s.scalars(select(SavedConversation).where(SavedConversation.owner == owner)
                                                        .order_by(SavedConversation.updated_at.desc()))]

    def load_one(self, s: Session, owner: str, conv_id: str) -> dict | None:
        row = s.get(SavedConversation, conv_id)
        return self._json(s, row) if row is not None and row.owner == owner else None

    def heads(self, s: Session, owner: str) -> dict[str, dict[str, Any]]:
        count = select(func.count()).where(SavedMessage.conversation_id == SavedConversation.id).scalar_subquery()
        rows: Any = s.execute(select(SavedConversation, count).where(SavedConversation.owner == owner))
        return {r.id: {"id": r.id, "title": self.codec.unseal(r.title), "created_at": r.created_at,
                       "updated_at": r.updated_at, "messages": range(n)} for r, n in rows}

    def delete_conversation(self, owner: str, conv_id: str, s: Session | None = None) -> int:
        with self._begin(s) as t:
            mine = select(SavedConversation.id).where(SavedConversation.id == conv_id, SavedConversation.owner == owner)
            return _delete_saved(t, list(t.scalars(mine)))

    def delete_all(self, owner: str, s: Session | None = None) -> int:
        with self._begin(s) as t:
            return _delete_saved(t, list(t.scalars(select(SavedConversation.id).where(SavedConversation.owner == owner))))

    def purge_older_than(self, cutoff: float) -> int:
        with self._begin(None) as t:
            old = select(SavedConversation.id).where(SavedConversation.updated_at < cutoff)
            t.execute(delete(SavedMessage).where(SavedMessage.conversation_id.in_(old)))
            return t.execute(delete(SavedConversation).where(SavedConversation.updated_at < cutoff)).rowcount

    def reseal_all(self) -> int:
        """Encrypt every saved chat with the current key (key rotation, and chats saved before Phase 24)."""
        seal, unseal = self.codec.seal, self.codec.unseal
        with self._begin(None) as t:
            rows = t.scalars(select(SavedConversation)).all()
            for r in rows:
                r.title = seal(unseal(r.title))
            for m in t.scalars(select(SavedMessage)):
                m.content = seal(unseal(m.content))
                m.refs = seal(unseal(m.refs)) if m.refs else None
        return len(rows)

    def not_with_active_key(self) -> int:
        """Saved chats that still need an older key. What was saved in plain text before Phase 24 counts as well."""
        with self.db.session_factory() as s:
            values = [v for col in (SavedConversation.title, SavedMessage.content, SavedMessage.refs)
                      for v in s.scalars(select(col).where(col.is_not(None)))]
        return sum(not get_keyring().is_current(v) for v in values if v)


def _delete_saved(s: Session, ids: list[str]) -> int:
    if not ids:
        return 0
    s.execute(delete(SavedMessage).where(SavedMessage.conversation_id.in_(ids)))
    s.execute(delete(SavedConversation).where(SavedConversation.id.in_(ids)))
    ledger.record_after_commit(s, "chat", ids)
    return len(ids)


class SharedSessionStore(storage.SessionStore):
    """A session is a dict as before, read for one request. `conversations` holds heads; `open` reads the messages."""

    def __init__(self, db: Database, codec, on_outage: Callable[[], None] = lambda: None) -> None:
        saved: Any = SavedChats(db, codec)            # same interface as chatbot.storage.Database
        super().__init__(saved)
        self.db: Any = saved
        self.database = db
        self._failed_until = 0.0
        self._on_outage = on_outage

    @property
    def degraded(self) -> bool:
        """The database failed a moment ago: conversations are kept in this process only."""
        return time.monotonic() < self._failed_until

    # ------------------------------------------------------------------ encryption with the visitor's own key
    @staticmethod
    def _key(sid: str) -> str:
        return hashlib.sha256(b"preventvital-chat-session:" + sid.encode()).hexdigest()

    @staticmethod
    def _box(sid: str) -> Fernet:
        key = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"preventvital-chat-session-v1").derive(sid.encode())
        return Fernet(base64.urlsafe_b64encode(key))

    @staticmethod
    def _pack(box: Fernet, data: dict) -> str:
        return box.encrypt(json.dumps(data, separators=(",", ":")).encode()).decode()

    @staticmethod
    def _unpack(box: Fernet, text: str) -> dict:
        try:
            return json.loads(box.decrypt(text.encode()))
        except InvalidToken as exc:
            raise EncryptionError("a chat session cannot be opened with this cookie") from exc

    # ------------------------------------------------------------------ outage of the database
    def _outage(self, exc: Exception) -> None:
        self._failed_until = time.monotonic() + RETRY_DATABASE_AFTER
        self._on_outage()
        log.error("the shared chat memory is unavailable (%s); this process keeps new messages in memory",
                  type(exc).__name__)

    def _in_memory(self, sid: str, owner: str) -> dict:
        sess = super().get(sid, owner)
        sess["memory"] = True
        return sess

    # ------------------------------------------------------------------ sessions
    def get(self, sid: str, owner: str) -> dict:
        if time.monotonic() < self._failed_until:
            return self._in_memory(sid, owner)
        try:
            with self.database.session_factory.begin() as s:
                sess = self._read(s, sid, owner)
        except SQLAlchemyError as exc:
            self._outage(exc)
            return self._in_memory(sid, owner)
        return sess

    def _read(self, s: Session, sid: str, owner: str) -> dict:
        key, box, now = self._key(sid), self._box(sid), utcnow()
        sess: dict = {"sid": sid, "owner": owner, "profile": {}, "persist": False, "conversations": {}}
        row = s.get(ChatSession, key)
        if row is None or row.expires_at <= now:
            return sess
        if row.expires_at < now + TTL - RENEW_AFTER:
            row.expires_at = now + TTL
        content = self._unpack(box, row.content)
        # The owner is fixed when the session starts. A changed device cookie does not open another device's saved chats.
        sess.update(owner=content["owner"], profile=content["profile"], persist=content["persist"])
        saved = self.db.heads(s, sess["owner"]) if sess["persist"] else {}
        for r in s.scalars(select(ChatSessionConversation).where(ChatSessionConversation.key_hash == key)):
            head = self._unpack(box, r.head)
            if head.pop("saved", False) and sess["persist"] and r.conversation_id not in saved:
                s.delete(r)             # deleted in another window of the same browser
                continue
            sess["conversations"][r.conversation_id] = {**head, "messages": range(head["count"])}
        for cid, head in saved.items():
            sess["conversations"].setdefault(cid, head)
        return sess

    def _locked(self, s: Session, sess: dict) -> ChatSession:
        """The session row, locked until the end of the transaction and created when this is the first change."""
        key = self._key(sess["sid"])
        row = s.scalar(select(ChatSession).where(ChatSession.key_hash == key).with_for_update())
        if row is not None and row.expires_at <= utcnow():
            s.execute(delete(ChatSessionConversation).where(ChatSessionConversation.key_hash == key))
            s.delete(row)
            s.flush()
            row = None
        if row is None:
            row = ChatSession(key_hash=key, content=self._settings(sess), expires_at=utcnow() + TTL)
            s.add(row)
            s.flush()
        row.expires_at = utcnow() + TTL
        return row

    def _settings(self, sess: dict) -> str:
        return self._pack(self._box(sess["sid"]), {k: sess[k] for k in ("owner", "profile", "persist")})

    @staticmethod
    def _find(s: Session, row: ChatSession, conv_id: str) -> ChatSessionConversation | None:
        return s.get(ChatSessionConversation, (row.key_hash, conv_id), populate_existing=True)

    def _write(self, s: Session, sess: dict, row: ChatSession, conv: dict) -> None:
        box = self._box(sess["sid"])
        head = {k: conv[k] for k in ("id", "title", "created_at", "updated_at")}
        head |= {"count": len(conv["messages"]), "saved": bool(sess["persist"] and conv["messages"])}
        body = {"messages": conv["messages"], "state": conv["state"]}
        r = self._find(s, row, conv["id"])
        if r is None:
            r = ChatSessionConversation(key_hash=row.key_hash, conversation_id=conv["id"])
            s.add(r)
        r.head, r.body = self._pack(box, head), self._pack(box, body)

    def _load(self, s: Session, sess: dict, conv_id: str) -> dict | None:
        r = s.get(ChatSessionConversation, (self._key(sess["sid"]), conv_id))
        if r is None:
            return self.db.load_one(s, sess["owner"], conv_id) if sess["persist"] else None
        box = self._box(sess["sid"])
        head = self._unpack(box, r.head)
        return {**{k: head[k] for k in ("id", "title", "created_at", "updated_at")}, **self._unpack(box, r.body)}

    def open(self, sess: dict, conv_id: str) -> dict | None:
        if sess.get("memory"):
            return super().open(sess, conv_id)
        if conv_id not in sess["conversations"]:
            return None
        with self.database.session_factory() as s:
            conv = self._load(s, sess, conv_id)
        if conv is not None:
            sess["conversations"][conv_id] = conv
        return conv

    # ------------------------------------------------------------------ changes
    def _refuse_in_outage(self, sess: dict) -> None:
        if sess.get("memory"):
            with self.database.session_factory() as s:       # raises, and the visitor is told that nothing was changed
                s.execute(select(1))
            raise SQLAlchemyError("the shared chat memory was unavailable")

    def _save_settings(self, sess: dict) -> None:
        self._refuse_in_outage(sess)
        with self.database.session_factory.begin() as s:
            self._locked(s, sess).content = self._settings(sess)

    def set_profile(self, sess: dict, profile: dict) -> None:
        sess["profile"] = profile
        if not sess.get("memory"):
            self._save_settings(sess)

    def set_persist(self, sess: dict, enabled: bool) -> None:
        self._refuse_in_outage(sess)
        sess["persist"] = bool(enabled)
        save = enabled and self.may_save()      # without release: saved chats can be opened, nothing new is saved
        with self.database.session_factory.begin() as s:
            row = self._locked(s, sess)
            row.content = self._settings(sess)
            if save:
                for cid in list(s.scalars(select(ChatSessionConversation.conversation_id).where(
                        ChatSessionConversation.key_hash == row.key_hash))):
                    conv = self._load(s, sess, cid)
                    if conv and conv["messages"]:
                        self._write(s, sess, row, conv)
                        self.db.save_conversation(sess["owner"], conv, s)
        sess.update(self.get(sess["sid"], sess["owner"]))

    def new_conversation(self, sess: dict) -> dict:
        if sess.get("memory"):
            return super().new_conversation(sess)
        now = time.time()
        conv = {"id": uuid.uuid4().hex, "title": "New chat", "created_at": now, "updated_at": now,
                "messages": [], "state": {"symptoms": [], "last_topic": None}}
        try:
            with self.database.session_factory.begin() as s:
                row = self._locked(s, sess)
                self._drop_oldest(s, sess, row)
                self._write(s, sess, row, conv)
        except SQLAlchemyError as exc:           # the answer comes first; this conversation is not kept
            self._outage(exc)
        sess["conversations"][conv["id"]] = conv
        return conv

    def _drop_oldest(self, s: Session, sess: dict, row: ChatSession) -> None:
        kept = {r.conversation_id: r for r in s.scalars(select(ChatSessionConversation).where(
            ChatSessionConversation.key_hash == row.key_hash))}
        box = self._box(sess["sid"])
        while len(kept) >= storage.MAX_CONVERSATIONS:
            oldest = min(kept, key=lambda k: self._unpack(box, kept[k].head)["updated_at"])
            s.delete(kept.pop(oldest))
            sess["conversations"].pop(oldest, None)
        s.flush()

    def add_exchange(self, sess: dict, conv: dict, user_text: str, response: dict) -> None:
        if sess.get("memory"):
            super().add_exchange(sess, conv, user_text, response)
            return
        before, state = len(conv["messages"]), conv["state"]
        self._append(conv, user_text, response)
        try:
            with self.database.session_factory.begin() as s:
                row = self._locked(s, sess)
                current = self._load(s, sess, conv["id"])
                if current is None:
                    return                      # deleted while the answer was being written: it stays deleted
                if len(current["messages"]) != before:      # another request wrote in between: keep both
                    self._append(current, user_text, response)
                    current["state"] = state
                    conv.update(current)
                self._write(s, sess, row, conv)
                if sess["persist"] and self.may_save():
                    self.db.save_conversation(sess["owner"], conv, s)
        except SQLAlchemyError as exc:
            self._outage(exc)

    def delete(self, sess: dict, conv_id: str) -> bool:
        self._refuse_in_outage(sess)
        existed = sess["conversations"].pop(conv_id, None) is not None
        with self.database.session_factory.begin() as s:
            row = self._locked(s, sess)
            s.execute(delete(ChatSessionConversation).where(ChatSessionConversation.key_hash == row.key_hash,
                                                            ChatSessionConversation.conversation_id == conv_id))
            self.db.delete_conversation(sess["owner"], conv_id, s)      # always remove any saved copy
        return existed

    def delete_all(self, sess: dict) -> None:
        self._refuse_in_outage(sess)
        sess["conversations"].clear()
        with self.database.session_factory.begin() as s:
            row = self._locked(s, sess)
            s.execute(delete(ChatSessionConversation).where(ChatSessionConversation.key_hash == row.key_hash))
            self.db.delete_all(sess["owner"], s)


# --------------------------------------------------------------------------- housekeeping
def saved_chats() -> SavedChats:
    """For work that opens no text. PreventVital's hourly work does it too while both applications share one database."""
    store = current_app.extensions.get("medibot_store")
    return store.db if store else SavedChats(current_app.extensions["preventvital"].db, None)


def housekeeping(saved: SavedChats) -> dict[str, int]:
    """The part of the hourly maintenance that is about chats, for a server that runs MediBot alone."""
    days = current_app.extensions["preventvital"].cfg["MEDIBOT_SAVED_CHAT_DAYS"]
    out = {"saved_chats": saved.purge_older_than(time.time() - days * 86400)}
    with saved.db.session_factory.begin() as s:
        out["chat_sessions"] = purge_expired_sessions(s)
        out["deleted_again_after_restore"] = reapply_deletions(s)
    return out


def reseal_sessions() -> int:
    """Encrypt what open chats have said again with the current key."""
    n = 0
    with current_app.extensions["preventvital"].db.session_factory.begin() as s:
        for model, columns in ENCRYPTED_COLUMNS.items():
            for row in s.scalars(select(model).with_for_update()):
                for column in columns:
                    flag_modified(row, column)
                n += 1
    return n


def move_earlier_file(saved: SavedChats) -> int:
    old = os.environ.get("MEDIBOT_DB_PATH")
    return move_saved_file(old, saved) if old and not saved.db.url.endswith(old) else 0


def purge_expired_sessions(s: Session, now: datetime | None = None) -> int:
    old = select(ChatSession.key_hash).where(ChatSession.expires_at <= (now or utcnow()))
    s.execute(delete(ChatSessionConversation).where(ChatSessionConversation.key_hash.in_(old)))
    return delete_rows(s, delete(ChatSession).where(ChatSession.expires_at <= (now or utcnow())))


def reapply_deletions(s: Session) -> int:
    """After a backup was restored: delete again the saved chats that were deleted after the backup was made."""
    gone, n = ledger.ids("chat"), 0
    for i in range(0, len(gone), 500):
        part = gone[i:i + 500]
        s.execute(delete(SavedMessage).where(SavedMessage.conversation_id.in_(part)))
        n += delete_rows(s, delete(SavedConversation).where(SavedConversation.id.in_(part)))
    return n


def move_saved_file(path: str | Path, saved: SavedChats) -> int:
    """Move the chats of an earlier release from its SQLite file into the database, then empty the file: a chat that is
    deleted later must not return from there."""
    path = Path(path)
    if not path.is_file():
        return 0
    old = storage.Database(path)
    old.codec = saved.codec
    with sqlite3.connect(path) as c:
        owners = [o for (o,) in c.execute("SELECT DISTINCT owner FROM conversations")]
    moved = 0
    with saved.db.session_factory.begin() as s:
        for owner in owners:
            for conv in old.load_conversations(owner):
                if s.get(SavedConversation, conv["id"]) is None:
                    saved.save_conversation(owner, conv, s)
                    moved += 1
    with sqlite3.connect(path) as c:
        c.execute("DELETE FROM messages")
        c.execute("DELETE FROM conversations")
    with sqlite3.connect(path) as c:
        c.execute("VACUUM")
    return moved
