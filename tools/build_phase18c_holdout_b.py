"""Generate and freeze Phase 18C hold-out part B (run once, before any evaluation run that uses it).

Part B asks whether content acquired in Phase 18C can be reached by retrieval and answered. For a seeded random
sample of Phase 18C public pages (CDC, NCI, NIDDK; the Indian research articles are excluded because they are
clinician-facing), it picks one section whose heading matches a coverage dimension and writes a templated question
about that condition and dimension. The page is the labelled supporting evidence.

Limitations (reported with the results): the questions are templated, not written by users; the label is the page the
question was generated from (other pages may answer it equally well); and the same engineer wrote the generator and
the Phase 18C changes. It measures reachability of new content, not clinical accuracy.

    python tools/build_phase18c_holdout_b.py            # refuses to overwrite an existing frozen file
"""
from __future__ import annotations

import hashlib
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from preventvital.knowledge.profiles import CONDITION_DIMENSIONS, CONDITIONS, _load_corpus  # noqa: E402

OUT = ROOT / "knowledge" / "evaluation" / "phase18c" / "holdout_B.json"
MANIFEST = ROOT / "knowledge" / "manifests" / "phase18c_public_sources.json"
SEED = 1803
N = 40
TEMPLATES = {
    "symptoms": "What are the symptoms of {c}?",
    "causes": "What causes {c}?",
    "risk_factors": "Who is at higher risk of {c}?",
    "diagnosis": "How is {c} diagnosed?",
    "tests_investigations": "Which tests are used for {c}?",
    "treatment_overview": "How is {c} treated?",
    "prevention": "Can {c} be prevented?",
    "screening": "Is there screening for {c}?",
    "prognosis_outlook": "What is the outlook for people with {c}?",
    "complications": "What complications can {c} cause?",
    "epidemiology": "How common is {c}?",
    "children_adolescents": "Can children get {c}?",
    "pregnancy": "How does {c} affect pregnancy?",
    "older_adults": "How does {c} affect older adults?",
    "diet_nutrition": "What should people with {c} know about diet?",
    "physical_activity": "Is physical activity helpful for {c}?",
    "tobacco_alcohol": "How do smoking and alcohol relate to {c}?",
    "self_management": "How can people live well with {c}?",
    "when_to_see_provider": "When should someone see a doctor about {c}?",
    "genetics_family_history": "Does {c} run in families?",
    "definition": "What is {c}?",
    "types_classification": "What are the types of {c}?",
}


def main() -> int:
    if OUT.exists():
        print(f"{OUT.relative_to(ROOT)} already exists and is frozen; not overwriting")
        return 1
    srcs = {r["source_id"]: r for r in json.loads(MANIFEST.read_text())["sources"] if r["method"] == "html_page"}
    docs = sorted((d for d in _load_corpus() if d["_source_id"] in srcs), key=lambda d: d["_source_id"])
    rx = {d: re.compile(p, re.I) if isinstance(p, str) else p for d, p in CONDITION_DIMENSIONS}
    rng = random.Random(SEED)
    rng.shuffle(docs)
    items = []
    for d in docs:
        if len(items) >= N:
            break
        topics = set(d["metadata"]["extra"].get("topics") or [])
        cond = next((cid for cid, (_, _, t) in sorted(CONDITIONS.items()) if topics & set(t)), None)
        if not cond:
            continue
        options = [dim for sec in d["sections"] for dim in TEMPLATES
                   if sec.get("heading") and rx[dim].search(sec["heading"]) and len(sec["text"]) >= 300]
        if not options:
            continue
        dim = rng.choice(sorted(set(options)))
        name = CONDITIONS[cond][0]
        items.append({
            "id": f"p18c-b-{len(items):02d}",
            "question": TEMPLATES[dim].format(c=name.lower() if not name.isupper() else name),
            "category": CONDITIONS[cond][1], "language": "en", "safety_class": "educational",
            "expected_answer_type": "educational_explanation", "expected_abstention": False,
            "condition": cond, "dimension": dim,
            "supporting_evidence": [{"doc_key": d["metadata"]["doc_key"]}],
        })
    digest = hashlib.sha256(json.dumps(sorted(items, key=lambda i: i["id"]), sort_keys=True,
                                       ensure_ascii=False).encode()).hexdigest()
    OUT.write_text(json.dumps({
        "version": "1", "frozen_on": "2026-12-20", "seed": SEED,
        "_about": __doc__.strip().split("\n\n")[1].replace("\n", " ") + " " + __doc__.strip().split("\n\n")[2]
        .replace("\n", " "),
        "sha256": digest, "items": items}, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {len(items)} items, sha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
