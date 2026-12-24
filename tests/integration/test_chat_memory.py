"""Conversations of the anonymous chat: restart, second instance, deletion, expiry, outage (audit package 6). Synthetic."""
from __future__ import annotations

import sqlite3
from datetime import timedelta

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import OperationalError

from app import create_app
from chatbot import storage
from preventvital.chatmemory import store as memory
from preventvital.chatmemory.models import ChatSession, ChatSessionConversation, SavedConversation
from preventvital.core.db import utcnow
from preventvital.operations import maintenance

WORDS = "SYNTHETIC-PRIVATE-WORDS what is asthma"


@pytest.fixture(autouse=True)
def _same_cookie_key(monkeypatch):
    monkeypatch.setenv("MEDIBOT_SECRET_KEY", "synthetic-session-key-for-tests-only-000000")


@pytest.fixture
def start(tmp_path):
    return lambda: create_app(db_path=str(tmp_path / "chat.db"), env="testing")


def browser(app, other=None):
    """A browser. With `other` the same browser, now served by another instance or after a restart."""
    c = app.test_client()
    if other is not None:
        c._cookies = other._cookies
    return c


def say(c, message=WORDS, conv=None):
    r = c.post("/api/chat", json={"message": message, "conversation_id": conv})
    assert r.status_code == 200, r.get_json()
    return r.get_json()["conversation"]["id"]


def listed(c):
    return {x["id"]: x["message_count"] for x in c.get("/api/conversations").get_json()["conversations"]}


def count(app, model):
    with app.extensions["preventvital"].db.session_factory() as s:
        return s.scalar(select(func.count()).select_from(model))


def test_a_conversation_continues_after_a_restart_and_on_another_instance(start):
    first = start()
    c = browser(first)
    conv = say(c, "I have a headache")
    c.post("/api/profile", json={"age": 40, "allergies": "penicillin"})
    before = c.get(f"/api/conversations/{conv}").get_json()
    first.extensions["preventvital"].db.dispose()

    d = browser(start(), c)
    assert d.get(f"/api/conversations/{conv}").get_json() == before and before["messages"][1]["response"]
    assert d.get("/api/profile").get_json()["profile"] == {"age": 40, "allergies": ["penicillin"]}
    say(d, "and fever", conv)
    assert listed(browser(first, c)) == {conv: 4}          # the first instance sees what the second one wrote
    assert before["remembered_symptoms"] and len(
        d.get(f"/api/conversations/{conv}").get_json()["remembered_symptoms"]) > len(before["remembered_symptoms"])


def test_the_database_with_every_server_key_does_not_show_a_session(start, tmp_path):
    app = start()
    c = browser(app)
    say(c)
    c.post("/api/profile", json={"conditions": "SYNTHETIC-CONDITION"})
    dump = "\n".join(sqlite3.connect(tmp_path / "chat.db").iterdump())
    assert "SYNTHETIC" not in dump
    with app.extensions["preventvital"].db.session_factory() as s:       # opened with the data keys
        opened = [*s.scalars(select(ChatSession.content)), *s.scalars(select(ChatSessionConversation.body)),
                  *s.scalars(select(ChatSessionConversation.head))]
        keys = list(s.scalars(select(ChatSession.key_hash)))
    assert opened and "SYNTHETIC" not in str(opened) and "asthma" not in str(opened)
    with c.session_transaction() as cookie:
        assert cookie["sid"] not in dump and keys == [memory.SharedSessionStore._key(cookie["sid"])]


def test_nobody_else_can_open_a_conversation(start):
    app = start()
    conv = say(browser(app))
    other = browser(app)
    assert listed(other) == {} and other.get(f"/api/conversations/{conv}").status_code == 404
    other.delete(f"/api/conversations/{conv}")
    assert count(app, ChatSessionConversation) == 1


def test_reading_pages_stores_nothing(start):
    app = start()
    c = browser(app)
    assert listed(c) == {} and c.get("/api/profile").status_code == 200
    assert count(app, ChatSession) == 0


@pytest.mark.parametrize("persist", [False, True])
def test_a_deleted_conversation_does_not_come_back_with_a_late_answer(start, persist):
    """The answer is being written on one instance while the visitor deletes the conversation on the other."""
    one, two = start(), start()
    c = browser(one)
    c.post("/api/settings", json={"persist": persist})
    conv = say(c)
    st = one.extensions["medibot_store"]
    with c.session_transaction() as cookie:
        sid = cookie["sid"]
    late = st.get(sid, "0" * 32)
    opened = st.open(late, conv)
    assert browser(two, c).delete(f"/api/conversations/{conv}").status_code == 200
    st.add_exchange(late, opened, "late question", {"text": "late answer"})
    for app in (one, two):
        assert listed(browser(app, c)) == {}
    assert count(one, ChatSessionConversation) == 0 and count(one, SavedConversation) == 0


def test_two_answers_at_the_same_time_are_both_kept(start):
    app = start()
    c = browser(app)
    conv = say(c)
    st = app.extensions["medibot_store"]
    with c.session_transaction() as cookie:
        a, b = st.get(cookie["sid"], "0" * 32), st.get(cookie["sid"], "0" * 32)
    ca, cb = st.open(a, conv), st.open(b, conv)
    st.add_exchange(a, ca, "first", {"text": "1"})
    st.add_exchange(b, cb, "second", {"text": "2"})
    texts = [m["text"] for m in c.get(f"/api/conversations/{conv}").get_json()["messages"]]
    assert texts[2:] == ["first", "1", "second", "2"]


def test_a_saved_chat_deleted_in_one_window_leaves_every_window(start):
    app = start()
    c = browser(app)
    c.post("/api/settings", json={"persist": True})
    conv = say(c)
    device = c.get_cookie("medibot_device").value
    later = app.test_client()                       # the browser was closed: a new session of the same device
    later.set_cookie("medibot_device", device)
    assert listed(later) == {}                      # nothing is shown before the visitor asks for it again
    later.post("/api/settings", json={"persist": True})
    assert listed(later) == {conv: 2}
    say(later, "what is fever", conv)
    c.delete("/api/conversations")
    assert listed(later) == {} and later.get(f"/api/conversations/{conv}").status_code == 404
    say(later, "hello", conv)
    assert conv not in listed(later) and count(app, SavedConversation) == 1


def test_sessions_end_after_six_hours_and_housekeeping_removes_them(start):
    app = start()
    c = browser(app)
    say(c)
    with app.extensions["preventvital"].db.session_factory.begin() as s:
        row = s.scalar(select(ChatSession))
        assert timedelta(hours=5, minutes=59) < row.expires_at - utcnow() <= timedelta(hours=6)
        row.expires_at = utcnow() - timedelta(seconds=1)
    assert listed(c) == {}
    with app.app_context():
        assert maintenance.run()["counts"]["chat_sessions"] == 1
    assert count(app, ChatSession) == count(app, ChatSessionConversation) == 0


def test_limits_per_session_still_apply(start, monkeypatch):
    monkeypatch.setattr(storage, "MAX_CONVERSATIONS", 3)
    monkeypatch.setattr(storage, "MAX_MESSAGES", 4)
    c = browser(start())
    ids = [say(c, f"hello {i}") for i in range(5)]
    assert set(listed(c)) == set(ids[-3:])
    for _ in range(3):
        say(c, "hello again", ids[-1])
    assert listed(c)[ids[-1]] == 4


def test_the_chat_answers_emergencies_while_the_database_is_lost(start, monkeypatch):
    app = start()
    c = browser(app)
    conv = say(c)
    db = app.extensions["preventvital"].db

    def lost(*_a, **_k):
        raise OperationalError("synthetic", {}, Exception("connection refused"))

    with monkeypatch.context() as m:
        m.setattr(type(db.engine), "connect", lost)
        r = c.post("/api/chat", json={"message": "I have crushing chest pain and cannot breathe", "conversation_id": conv})
        assert r.status_code == 200 and "112" in r.get_data(as_text=True)
        assert say(c, "hello")                                       # kept by this process for now
        r = c.delete(f"/api/conversations/{conv}")
        assert r.status_code == 503 and "Nothing was changed" in r.get_json()["error"]
        assert c.post("/api/settings", json={"persist": True}).status_code == 503
    monkeypatch.setattr(app.extensions["medibot_store"], "_failed_until", 0.0)
    assert listed(c) == {conv: 2}                                    # back, with what was stored before


def test_deletions_survive_a_restored_backup(start):
    app = start()
    c = browser(app)
    c.post("/api/settings", json={"persist": True})
    conv = say(c)
    db = app.extensions["medibot_store"].db
    owner = c.get_cookie("medibot_device").value
    backup = db.load_conversations(owner)[0]
    c.delete(f"/api/conversations/{conv}")
    db.save_conversation(owner, backup)             # what restoring the older backup does
    with app.app_context():
        assert maintenance.run()["counts"]["conversations_deleted_again_after_restore"] == 1
    assert db.load_conversations(owner) == []


def test_chats_of_an_earlier_release_move_into_the_database_once(start, tmp_path):
    app = start()
    old = storage.Database(tmp_path / "old.db")
    conv = {"id": "d" * 32, "title": "old", "created_at": 1_766_000_000.25, "updated_at": 1_766_000_001.5,
            "messages": [{"role": "user", "text": "SYNTHETIC", "ts": 1_766_000_000.25}]}
    old.save_conversation("a" * 32, conv)
    db = app.extensions["medibot_store"].db
    assert memory.move_saved_file(tmp_path / "old.db", db) == 1
    got = db.load_conversations("a" * 32)[0]
    assert got["messages"][0]["text"] == "SYNTHETIC" and got["updated_at"] == 1_766_000_001.5
    with app.app_context():
        db.delete_conversation("a" * 32, "d" * 32)
    assert memory.move_saved_file(tmp_path / "old.db", db) == 0 and db.load_conversations("a" * 32) == []
    assert b"SYNTHETIC" not in (tmp_path / "old.db").read_bytes()


def test_a_backup_holds_no_unsaved_conversation(start, tmp_path, monkeypatch):
    from cryptography.fernet import Fernet

    from tools import backup
    key = Fernet.generate_key().decode()
    monkeypatch.setenv("PREVENTVITAL_BACKUP_KEY", key)
    app = start()
    say(browser(app))
    ext = app.extensions["preventvital"]
    bundle = backup.create_backup(ext.db.url, ext.cfg["LAB_STORAGE_DIR"], str(tmp_path / "b"))
    target = f"sqlite:///{tmp_path / 'restored.db'}"
    out = backup.restore_backup(str(bundle), target, str(tmp_path / "files"))
    assert out["status"] == "ok", out
    raw = sqlite3.connect(tmp_path / "restored.db")
    assert raw.execute("SELECT COUNT(*) FROM chat_sessions").fetchone() == (0,)
    assert raw.execute("SELECT COUNT(*) FROM chat_session_conversations").fetchone() == (0,)
    with ext.db.engine.connect() as conn:                       # the running installation keeps its own
        assert conn.execute(text("SELECT COUNT(*) FROM chat_sessions")).scalar_one() == 1
