"""
Conversation memory.

The conversations and the profile of a browser session end six hours after the
last use. A conversation is kept longer ONLY when the user explicitly turns on
"Save conversations on this device"; profile data (age, allergies, conditions,
medications) never is.

`SessionStore` keeps a session in the memory of this process. The application uses
`preventvital.chatmemory.store`, which adds shared, encrypted storage behind the
same operations and falls back to this class while its database is unavailable.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "database" / "medibot.db"
SESSION_TTL_SECONDS = 6 * 60 * 60
# Phase 24: bounds on memory that an anonymous visitor can use. Oldest entries go first.
MAX_SESSIONS = 5000
MAX_CONVERSATIONS = 100
MAX_MESSAGES = 400

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    owner TEXT NOT NULL,
    title TEXT NOT NULL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'bot')),
    content TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_conv_owner ON conversations(owner);
CREATE INDEX IF NOT EXISTS idx_msg_conv ON messages(conversation_id);
"""


class Database:
    """Thin SQLite wrapper (one connection per operation; safe across threads)."""

    def __init__(self, path: str | Path = DEFAULT_DB_PATH) -> None:
        self.path = str(path)
        self.codec = None        # Phase 24: object with seal(text) and unseal(text); set by the application
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as c:
            c.executescript(SCHEMA)
            if "refs" not in {r["name"] for r in c.execute("PRAGMA table_info(messages)")}:
                try:
                    # Audit package 1: which reviewed entries a reply used, so that it can be withheld later.
                    c.execute("ALTER TABLE messages ADD COLUMN refs TEXT")
                except sqlite3.OperationalError as exc:  # another worker added it in the same moment
                    if "duplicate column" not in str(exc):
                        raise

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _seal(self, text: str) -> str:
        return self.codec.seal(text) if self.codec else text

    def _unseal(self, text: str) -> str:
        return self.codec.unseal(text) if self.codec else text

    def _seal_refs(self, refs: dict | None) -> str | None:
        return None if refs is None else self._seal(json.dumps(refs, sort_keys=True))

    def _open_refs(self, stored: str | None) -> dict | None:
        try:
            refs = json.loads(self._unseal(stored)) if stored else None
        except ValueError:
            return None      # unreadable: treated as unknown, never as released
        return refs if isinstance(refs, dict) else None

    def reseal_all(self) -> int:
        """Encrypt every saved chat with the current key (key rotation, and chats saved before Phase 24)."""
        with self._conn() as c:
            convs = c.execute("SELECT id, title FROM conversations").fetchall()
            msgs = c.execute("SELECT id, content, refs FROM messages").fetchall()
            c.executemany("UPDATE conversations SET title=? WHERE id=?",
                          [(self._seal(self._unseal(r["title"])), r["id"]) for r in convs])
            c.executemany("UPDATE messages SET content=?, refs=? WHERE id=?",
                          [(self._seal(self._unseal(r["content"])),
                            self._seal(self._unseal(r["refs"])) if r["refs"] else None, r["id"]) for r in msgs])
        return len(convs)

    def purge_older_than(self, cutoff: float) -> int:
        with self._conn() as c:
            return c.execute("DELETE FROM conversations WHERE updated_at < ?", (cutoff,)).rowcount

    def save_conversation(self, owner: str, conv: dict) -> None:
        with self._conn() as c:
            c.execute("INSERT INTO conversations(id, owner, title, created_at, updated_at) VALUES (?,?,?,?,?) "
                      "ON CONFLICT(id) DO UPDATE SET title=excluded.title, updated_at=excluded.updated_at",
                      (conv["id"], owner, self._seal(conv["title"]), conv["created_at"], conv["updated_at"]))
            c.execute("DELETE FROM messages WHERE conversation_id=?", (conv["id"],))
            c.executemany("INSERT INTO messages(conversation_id, role, content, created_at, refs) VALUES (?,?,?,?,?)",
                          [(conv["id"], m["role"], self._seal(m["text"]), m["ts"], self._seal_refs(m.get("refs")))
                           for m in conv["messages"]])

    def load_conversations(self, owner: str) -> list[dict]:
        with self._conn() as c:
            rows = c.execute("SELECT * FROM conversations WHERE owner=? ORDER BY updated_at DESC", (owner,)).fetchall()
            out = []
            for r in rows:
                msgs = c.execute("SELECT role, content, created_at, refs FROM messages WHERE conversation_id=? ORDER BY id",
                                 (r["id"],)).fetchall()
                out.append({"id": r["id"], "title": self._unseal(r["title"]), "created_at": r["created_at"],
                            "updated_at": r["updated_at"], "state": {"symptoms": [], "last_topic": None},
                            "messages": [{"role": m["role"], "text": self._unseal(m["content"]), "ts": m["created_at"], "response": None,
                                          "refs": self._open_refs(m["refs"])}
                                         for m in msgs]})
            return out

    def delete_conversation(self, owner: str, conv_id: str) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM conversations WHERE id=? AND owner=?", (conv_id, owner))

    def delete_all(self, owner: str) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM conversations WHERE owner=?", (owner,))


class SessionStore:
    """In-memory per-browser session data with optional SQLite persistence."""

    # Whether a chat may be stored beyond this session. None: not known now. Set by operations/anonymous.py.
    may_save: Callable[[], bool | None] = staticmethod(lambda: True)

    def __init__(self, db: Database) -> None:
        self.db = db
        self._sessions: dict[str, dict] = {}
        self._lock = threading.Lock()

    # ----------------------------------------------------------- sessions
    def get(self, sid: str, owner: str) -> dict:
        with self._lock:
            self._expire()
            sess = self._sessions.get(sid)
            if sess is None:
                while len(self._sessions) >= MAX_SESSIONS:
                    del self._sessions[min(self._sessions, key=lambda k: self._sessions[k]["touched"])]
                sess = {"owner": owner, "profile": {}, "persist": False, "conversations": {},
                        "touched": time.time()}
                self._sessions[sid] = sess
            sess["touched"] = time.time()
            return sess

    def _expire(self) -> None:
        cutoff = time.time() - SESSION_TTL_SECONDS
        for sid in [s for s, v in self._sessions.items() if v["touched"] < cutoff]:
            del self._sessions[sid]

    # ------------------------------------------------------- persistence
    def has_saved(self, sess: dict) -> bool:
        """Chats of this device from earlier. They stay open to the person even when no new chat may be saved."""
        return bool(self.db.load_conversations(sess["owner"]))

    def set_persist(self, sess: dict, enabled: bool) -> None:
        sess["persist"] = bool(enabled)
        if enabled:
            for conv in self.db.load_conversations(sess["owner"]):
                sess["conversations"].setdefault(conv["id"], conv)
        if enabled and self.may_save():
            for conv in sess["conversations"].values():
                if conv["messages"]:
                    self.db.save_conversation(sess["owner"], conv)

    # ----------------------------------------------------- conversations
    def open(self, sess: dict, conv_id: str) -> dict | None:
        return sess["conversations"].get(conv_id)

    def set_profile(self, sess: dict, profile: dict) -> None:
        sess["profile"] = profile

    def new_conversation(self, sess: dict) -> dict:
        now = time.time()
        conv = {"id": uuid.uuid4().hex, "title": "New chat", "created_at": now, "updated_at": now,
                "messages": [], "state": {"symptoms": [], "last_topic": None}}
        while len(sess["conversations"]) >= MAX_CONVERSATIONS:
            del sess["conversations"][min(sess["conversations"], key=lambda k: sess["conversations"][k]["updated_at"])]
        sess["conversations"][conv["id"]] = conv
        return conv

    @staticmethod
    def _append(conv: dict, user_text: str, response: dict) -> None:
        now = time.time()
        if not conv["messages"]:
            conv["title"] = (user_text[:40] + "…") if len(user_text) > 40 else user_text
        conv["messages"].append({"role": "user", "text": user_text, "ts": now, "response": None})
        conv["messages"].append({"role": "bot", "text": response.get("text", ""), "ts": now, "response": response,
                                 "refs": response.get("content_refs")})
        del conv["messages"][:-MAX_MESSAGES]
        conv["updated_at"] = now

    def add_exchange(self, sess: dict, conv: dict, user_text: str, response: dict) -> None:
        self._append(conv, user_text, response)
        if sess["persist"]:
            self.db.save_conversation(sess["owner"], conv)

    def delete(self, sess: dict, conv_id: str) -> bool:
        existed = sess["conversations"].pop(conv_id, None) is not None
        self.db.delete_conversation(sess["owner"], conv_id)  # always remove any saved copy
        return existed

    def delete_all(self, sess: dict) -> None:
        sess["conversations"].clear()
        self.db.delete_all(sess["owner"])  # always remove any saved copies
