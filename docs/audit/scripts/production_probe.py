"""What a person gets from a PRODUCTION-mode instance: content gates, cookies, staff reach. Synthetic accounts only."""
import json, os, re, sys, tempfile
sys.path.insert(0, "."); d = tempfile.mkdtemp()
for k, v in dict(MEDIBOT_SECRET_KEY="s" * 64, PREVENTVITAL_DATA_KEYS="synthetic-production-like-key-material-000000", PREVENTVITAL_ALLOW_SQLITE="1", PREVENTVITAL_LAB_STORAGE_DIR=d + "/f", PREVENTVITAL_KNOWLEDGE_DIR=d + "/k").items(): os.environ[k] = v
from app import create_app
from tests.foundation.conftest import Api, PASSWORD
app = create_app(db_path=d + "/p.db", env="production", overrides={"AUTO_MIGRATE": True})
def api(): a = Api(app); a.client.environ_base["HTTP_X_FORWARDED_PROTO"] = "https"; return a
def text(o): return " ".join(x for x in re.findall(r'"((?:[^"\\]|\\.)*)"', json.dumps(o, ensure_ascii=False)) if len(x) > 25)
a = api(); out = {"original_chat": {}, "vita": {}, "knowledge": {}}
r = a.client.get("/", environ_base={"HTTP_X_FORWARDED_PROTO": "https"}); out["cookies"] = [re.sub(r"=[^;]+", "=...", c, count=1) for c in r.headers.getlist("Set-Cookie")]
for q in ["What is dengue?", "How is typhoid treated?", "What medicine is used for tuberculosis?", "I have fever and headache for two days", "What are the side effects of metformin?", "How much paracetamol can an adult take?"]:
    j = a.client.post("/api/chat", json={"message": q}).get_json(); out["original_chat"][q] = {"intent": j.get("intent") or j.get("reply", {}).get("intent"), "text": text(j)[:420]}
j = a.client.post("/api/v1/knowledge/ask", json={"question": "What is hypertension?"}); out["knowledge"] = [j.status_code, text(j.get_json())[:300]]
b = api(); out["register"] = b.register("audit@example.test")["roles"]; out["cookies_signed_in"] = [re.sub(r"=[^;]+", "=...", c, count=1) for c in b.login("audit@example.test").headers.getlist("Set-Cookie")]
v = b.get("/api/v1/vita/status"); out["vita"] = json.loads(v.data)
print(json.dumps(out, indent=1, ensure_ascii=False))
