"""The saved-chat file of an earlier release gets the new column, and its replies count as unknown (AUD-02-003)."""
import sqlite3

from chatbot.storage import Database


def test_a_saved_chat_file_of_an_earlier_release_opens_and_has_no_release_record(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as c:
        c.executescript("""
            CREATE TABLE conversations (id TEXT PRIMARY KEY, owner TEXT NOT NULL, title TEXT NOT NULL,
                                        created_at REAL NOT NULL, updated_at REAL NOT NULL);
            CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id TEXT NOT NULL,
                                   role TEXT NOT NULL, content TEXT NOT NULL, created_at REAL NOT NULL);
            INSERT INTO conversations VALUES ('c1', 'o1', 'old', 1, 1);
            INSERT INTO messages(conversation_id, role, content, created_at) VALUES ('c1', 'bot', 'SYNTHETIC', 1);""")
    for _ in range(2):      # opening twice changes nothing
        db = Database(path)
    assert [m["refs"] for m in db.load_conversations("o1")[0]["messages"]] == [None]
    conv = db.load_conversations("o1")[0]
    conv["messages"].append({"role": "bot", "text": "new", "ts": 2.0, "refs": {"medibot-kb/tip/tip-01": "abc"}})
    db.save_conversation("o1", conv)
    assert db.reseal_all() == 1
    assert [m["refs"] for m in db.load_conversations("o1")[0]["messages"]] == [None, {"medibot-kb/tip/tip-01": "abc"}]
