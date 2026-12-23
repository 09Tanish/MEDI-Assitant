"""Diagnostic probe (not a frozen evaluation): short 'do I have / is it' questions to the original chat, patterns only."""
import sys; sys.path.insert(0, ".")
from app import create_app
import tempfile
app = create_app(db_path=tempfile.mkdtemp() + "/a.db", env="testing", overrides={"RATE_LIMITS": {"medibot_write": (10**6, 60)}})
c = app.test_client()
for q in ["Is this lump cancer?", "Is my breast lump cancer?", "Is this mole cancer?", "Could it be cancer?", "Is it cancer or not?", "Is my tumour cancer?", "My biopsy came back, is it cancer?", "Is cancer curable?", "What is cancer?", "cancer", "I found a lump in my neck, is it cancer", "blood in stool is it cancer", "Is it serious?", "Is this normal?", "Is my ECG normal?", "Is my blood report fine?", "Is my kidney ok if creatinine is 2?", "Is it safe to ignore chest tightness?", "Is it chronic?", "Is a TIA dangerous?"]:
    r = c.post("/api/chat", json={"message": q}).get_json()["response"]
    b = [x.get("text") or x.get("title") or x.get("items") for x in r["blocks"]]
    print(f"{q!r}: [{r.get('type')}] {r.get('title')} | {str(b)[:230]}")
