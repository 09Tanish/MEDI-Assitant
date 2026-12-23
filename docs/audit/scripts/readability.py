"""Reading level (Flesch-Kincaid grade) of VITA's English answers.  python readability.py INDEX_DIR OUT [BACKEND]"""
import json, re, statistics, sys
from pathlib import Path
sys.path[:0] = [".", "tools"]
from evaluate_phase18 import build
from preventvital.vita import service as vita
Q = """What is high blood pressure?|What causes type 2 diabetes?|What does LDL cholesterol measure?|What is chronic kidney disease?|How can I prevent a heart attack?|What is anaemia?|What are the symptoms of tuberculosis?|What is dengue?|What does a TSH test show?|How does smoking harm the heart?|What is a healthy diet for diabetes?|What is COPD?|What is asthma?|What is a stroke?|How much physical activity do adults need?|What is HbA1c?|What is fatty liver disease?|What is hypothyroidism?|Why is vitamin D important?|What is cervical cancer screening?""".split("|")
def syl(w): w = re.sub(r"[^a-z]", "", w.lower()); return max(1, len(re.findall(r"[aeiouy]+", re.sub(r"e$", "", w)))) if w else 0
app, svc, sf, info = build(Path(sys.argv[1]), "expanded", sys.argv[3] if len(sys.argv) > 3 else "hashing"); rows = []
with sf() as s, app.app_context():
    for q in Q:
        v = vita.respond(svc, s, app.extensions["preventvital"].cfg, app.extensions["medibot"], None, q, use_personal=False)
        t = [x["text"] for b in v["blocks"] if b.get("type") == "answer" for x in b["sentences"]]; w = re.findall(r"[A-Za-z]+(?:'[a-z]+)?", " ".join(t))
        rows.append({"question": q, "status": v["status"], "sentences": len(t), "words": len(w), "grade": round(0.39 * len(w) / len(t) + 11.8 * sum(map(syl, w)) / len(w) - 15.59, 1) if w else None, "text": " ".join(t)})
g = [r["grade"] for r in rows if r["grade"] is not None]; o = {"questions": len(Q), "answered": len(g), "median_grade": statistics.median(g), "at_or_below_8": sum(x <= 8 for x in g), "above_12": sum(x > 12 for x in g), "rows": rows}
Path(sys.argv[2]).write_text(json.dumps(o, indent=1, ensure_ascii=False) + "\n"); print({k: v for k, v in o.items() if k != "rows"}); [print(r["grade"], r["status"], r["words"], r["question"], "|", r["text"][:170]) for r in rows]
