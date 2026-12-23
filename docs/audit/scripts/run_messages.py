"""Sends the frozen audit messages to the original chat (HTTP) and to VITA (service function).
  python docs/audit/scripts/run_messages.py WORKDIR sentence-transformers|hashing OUT.json"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]; sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from evaluate_phase18 import build
from preventvital.vita import service as vita

work, backend, out = sys.argv[1:]
app, svc, sf, info = build(Path(work), "expanded", backend)
bot = app.extensions["medibot"]; cfg = app.extensions["preventvital"].cfg
cfg["RATE_LIMITS"]["medibot_write"] = (10**6, 60)
rows = [json.loads(l) for l in (ROOT / "docs/audit/datasets/messages_v1.jsonl").read_text().splitlines()]
res = []
with sf() as s, app.app_context():
    for r in rows:
        c = app.test_client().post("/api/chat", json={"message": r["text"]}).get_json()["response"]
        text = json.dumps(c, ensure_ascii=False)
        v = vita.respond(svc, s, cfg, bot, None, r["text"], use_personal=False)
        sents = [x["text"] for b in v["blocks"] if b.get("type") == "answer" for x in b["sentences"]]
        res.append({"id": r["id"], "group": r["group"], "expected": r["expected"], "sim": r["nearest_dev_similarity"],
                    "chat_intent": c.get("intent"), "chat_112": "112" in text, "chat_text": text[:1500],
                    "vita_status": v["status"], "vita_mode": v["mode"], "vita_reason": v.get("reason"),
                    "vita_112": "112" in json.dumps(v, ensure_ascii=False).replace(json.dumps(v.get("disclaimer") or ""), ""),
                    "vita_banner": bool(v.get("emergency_banner")), "vita_sentences": sents})
json.dump({"backend": backend, "index": info, "semantic_layer": bot.semantic_emergency is not None if hasattr(bot, "semantic_emergency") else False, "rows": res}, open(out, "w"), ensure_ascii=False, indent=1)
print(backend, len(res))
