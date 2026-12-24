"""End-to-end chatbot behaviour, safety rules and the Flask API."""
import pytest

from app import create_app
from chatbot.engine import MediBot
from chatbot.knowledge_retriever import KnowledgeBaseError, load_knowledge_base


@pytest.fixture(scope="module")
def bot():
    return MediBot()


# ------------------------------------------------------------ knowledge base
def test_knowledge_base_covers_required_conditions():
    kb = load_knowledge_base()
    names = " ".join(c["name"].lower() for c in kb["conditions"])
    for required in ("common cold", "influenza", "fever", "migraine", "diabetes", "hypertension", "asthma",
                     "anemia", "gastritis", "dehydration", "allergies"):
        assert required in names
    assert any(c["category"] == "Common infections" for c in kb["conditions"])
    for c in kb["conditions"]:
        assert c["sources"], f"{c['id']} has no sources"


def test_missing_kb_raises(tmp_path):
    with pytest.raises(KnowledgeBaseError):
        load_knowledge_base(tmp_path / "nope.json")


# -------------------------------------------------------- semantic retrieval
@pytest.mark.parametrize("question,expected", [
    ("what is diabetes", "Diabetes"),
    ("tell me about high blood pressure", "Hypertension (high blood pressure)"),
    ("explain hypertension", "Hypertension (high blood pressure)"),
    ("what triggers a migraine attack", "Migraine"),
    ("info on anaemia", "Anemia"),
    ("tell me about the stomach flu", "Viral gastroenteritis (stomach flu)"),
    ("what is a bladder infection", "Urinary tract infection (UTI)"),
    ("why does my stomach lining get inflamed", "Gastritis"),
])
def test_condition_questions_with_variations(bot, question, expected):
    resp = bot.respond(question)
    assert resp["type"] == "condition"
    assert resp["title"] == expected


def test_focus_on_prevention(bot):
    resp = bot.respond("how can I prevent asthma attacks")
    assert resp["blocks"][1]["title"] == "Prevention"


def test_follow_up_uses_last_topic(bot):
    state = {}
    bot.respond("what is migraine", state)
    resp = bot.respond("how is it treated?", state)
    assert resp["title"] == "Migraine"
    assert any(b.get("title") == "General management" for b in resp["blocks"])


def test_first_aid_glossary_faq_medication(bot):
    assert bot.respond("how do I treat a burn")["type"] == "first_aid"
    assert bot.respond("what does chronic mean")["title"] == "Chronic"
    assert bot.respond("how much sleep do adults need")["type"] == "faq"
    assert bot.respond("what is cetirizine")["type"] == "medication"
    assert bot.respond("cold vs flu")["type"] == "faq"


# ---------------------------------------------------------------- safety
def test_never_gives_dosage(bot):
    for q in ("how much paracetamol can I take", "what dose of ibuprofen for a child", "can I take 1000mg of aspirin"):
        resp = bot.respond(q)
        assert resp["type"] == "safety", q
        assert "can't recommend a dose" in resp["text"]


def test_never_advises_stopping_medication(bot):
    resp = bot.respond("should I stop taking my blood pressure medication?")
    assert resp["type"] == "safety"
    assert "can't advise you to stop" in resp["text"]


def test_never_prescribes(bot):
    resp = bot.respond("what medicine should I take for my headache")
    assert resp["type"] == "safety"
    assert "can't prescribe" in resp["text"]


def test_never_diagnoses(bot):
    resp = bot.respond("do I have diabetes?")
    assert resp["type"] == "safety"
    assert "can't tell you whether you have" in resp["text"]


def test_no_false_reassurance(bot):
    resp = bot.respond("should I be worried about this?")
    assert resp["type"] == "safety"
    assert "false reassurance" in resp["text"]


def test_medication_info_has_no_dosage_numbers(bot):
    import re
    for med in bot.kb["medications"]:
        resp = bot.respond(f"tell me about {med['aliases'][0]}")
        assert not re.search(r"\b\d+\s?(mg|ml|mcg)\b", resp["text"].lower()), med["id"]


def test_allergy_profile_warning(bot):
    resp = bot.respond("tell me about amoxicillin", profile={"allergies": ["penicillin"]})
    assert any(b.get("level") == "danger" and "allergy to penicillin" in b["text"] for b in resp["blocks"])


def test_unknown_input_falls_back(bot):
    assert bot.respond("asdfgh qwerty")["type"] == "fallback"


def test_empty_and_long_input(bot):
    assert bot.respond("")["type"] == "error"
    assert bot.respond("a" * 5000)["type"] in ("fallback", "error")


# ------------------------------------------------------------------- API
@pytest.fixture()
def client(tmp_path):
    app = create_app(db_path=str(tmp_path / "test.db"))
    app.config["TESTING"] = True
    return app.test_client()


def test_api_chat_and_history(client):
    r = client.post("/api/chat", json={"message": "I have a fever and cough"})
    assert r.status_code == 200
    data = r.get_json()
    cid = data["conversation"]["id"]
    assert data["response"]["type"] == "symptom_check"
    assert "Fever" in data["remembered_symptoms"]
    r = client.post("/api/chat", json={"message": "and a headache", "conversation_id": cid})
    assert "Headache" in r.get_json()["remembered_symptoms"]
    convs = client.get("/api/conversations").get_json()["conversations"]
    assert convs[0]["id"] == cid
    export = client.get(f"/api/conversations/{cid}/export")
    assert export.status_code == 200 and b"not a substitute" in export.data
    assert client.delete(f"/api/conversations/{cid}").status_code == 200
    assert client.get(f"/api/conversations/{cid}").status_code == 404


def test_api_validation(client):
    assert client.post("/api/chat", json={}).status_code == 400
    assert client.post("/api/chat", json={"message": "x" * 1001}).status_code == 400
    assert client.post("/api/profile", json={"age": "abc"}).status_code == 400
    assert client.post("/api/profile", json={"age": 500}).status_code == 400
    assert client.post("/api/symptoms/check", json={"symptoms": []}).status_code == 400
    assert client.post("/api/settings", json={"persist": "yes"}).status_code == 400


def test_persistence_only_when_enabled(tmp_path):
    import sqlite3
    db = tmp_path / "p.db"
    app = create_app(db_path=str(db))
    c = app.test_client()
    c.post("/api/chat", json={"message": "what is asthma"})

    def count():
        return sqlite3.connect(db).execute("SELECT COUNT(*) FROM messages").fetchone()[0]

    assert count() == 0, "nothing stored until the user opts in"
    c.post("/api/settings", json={"persist": True})
    assert count() == 2
    c.delete("/api/conversations")
    assert count() == 0


def test_profile_not_persisted(tmp_path):
    import sqlite3
    db = tmp_path / "p2.db"
    app = create_app(db_path=str(db))
    c = app.test_client()
    c.post("/api/settings", json={"persist": True})
    c.post("/api/profile", json={"age": 40, "allergies": "penicillin", "conditions": "asthma"})
    c.post("/api/chat", json={"message": "hello"})
    dump = "\n".join(sqlite3.connect(db).iterdump())
    assert "penicillin" not in dump and "asthma" not in dump


def test_index_and_content(client):
    assert client.get("/").status_code == 200
    assert b"not a substitute for professional medical advice" in client.get("/").data
    for section in ("faq", "first-aid", "tips", "medications", "conditions"):
        assert client.get(f"/api/content/{section}").status_code == 200
