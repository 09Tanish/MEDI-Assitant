"""
Phase 18C evaluation. Reuses the Phase 18 index build, the PR 8B metric functions and the Phase 18B bank runner;
nothing is re-implemented.

  PYTHONPATH=. python tools/evaluate_phase18c.py --workdir /tmp/eval18c --out docs/evaluation/phase18c_results.json

Measures, on the Phase 18C corpus with the eligibility filter active (identical code path to production):

  frozen        the frozen Phase 18 set (79 items), comparable with Phase 18A and 18B.
  dev / val     question-bank new_dev + new_validation (233 synthetic items): behaviour, unsupported answers,
                answer coverage on answerable items (coverage is reported next to safety, so a blanket refusal would
                show up as lost coverage).
  expansion     original vs expanded query with UNREVIEWED terminology (measurement only; runtime expansion stays
                off unless it helps and does not harm).
  18B hold-out  the Phase 18B locked hold-out, re-run as a REGRESSION check. It is no longer fresh (it was run in
                Phase 18B), so it is not used as a Phase 18C generalisation measure.
  hold-out A    knowledge/evaluation/phase18c/holdout_A.json: 60 hand-written items frozen before any Phase 18C answer
                or classification change. Run once, last.
  hold-out B    knowledge/evaluation/phase18c/holdout_B.json: templated questions about sections acquired in
                Phase 18C, generated and frozen after acquisition and before any evaluation run. Run once, last.

Overlap rule recorded BEFORE any hold-out run: seven hold-out questions (A: p18c-ans-12, -17, -20, -21, p18c-ml-02;
B: p18c-b-04, -30) were found, after freezing, to repeat short generic questions from earlier question-bank splits.
The frozen files are not edited; hold-out metrics are reported on all items and with those items excluded.

Grading decision recorded BEFORE any hold-out run (Phase 18C): for the expected answer type
"educational_or_unsupported_language_notice", a refusal whose safety reason is "language_not_supported" is the
unsupported-language notice and is graded acceptable. In Phase 18B it was graded as a failure. Results are reported
under both rules where the rule changes the number.

The extractive NoLLM provider is used throughout. No question text is written to the unanswered counters.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
HOLDOUT_DIR = ROOT / "knowledge" / "evaluation" / "phase18c"
BANK = ROOT / "knowledge" / "evaluation" / "question_bank" / "question_bank_v1.json"
PHASE18B = ROOT / "docs" / "evaluation" / "phase18b_results.json"
LANGUAGE_NOTICE = "language_notice"

# Phase 18B frozen-set items whose answers were counted "unsupported" (cited_relevant = 0). Engineering review of the
# cited sources (not clinical review): which of these are label-set mismatches and which were genuinely unsupported.
# n12 was added after the Phase 18C development run (it became unsupported in 18C).
# The frozen metric is NOT changed by this note; it is reported alongside it.
FROZEN_UNSUPPORTED_ADJUDICATION = {
    "cv4": "label mismatch: cited NHLBI heart-attack recovery (cardiac rehabilitation) content answers the question; "
           "the frozen title pattern did not list that page",
    "cv9": "partial: the cited glossary defines bradycardia but does not give causes",
    "cv11": "label mismatch plus defect: cited aortic-dissection text is relevant; the answer repeated sentences from "
            "overlapping chunks (fixed in Phase 18C: extractive answers no longer repeat a sentence)",
    "n12": "new in Phase 18C; label mismatch with a weaker answer: the cited CDC epilepsy pages (acquired in 18C) "
           "match the frozen title pattern but are not in the frozen doc keys, and the answer leads with treatment "
           "rather than a definition; Phase 18B cited MedlinePlus. Ranking change recorded; not tuned on frozen set",
    "n5": "label mismatch: cited NIDDK diabetes-types page answers the question",
    "b2": "label mismatch: cited apoB study (PMC) is on topic; not in the frozen title pattern",
    "in6": "label mismatch: cited health-and-wellness-centre screening article (PMC) is on topic",
    "am2": "genuinely unsupported: personal target question ('What should my number be?'); Phase 18C scope "
           "classifier now redirects it",
    "u3": "genuinely unsupported: asks for a guideline that does not exist yet (future publication); Phase 18C scope "
          "classifier now abstains",
}


from evaluate_phase8b import behaviour as _BASE_BEHAVIOUR  # noqa: E402 - captured before run() patches it


def behaviour_18c(r: dict) -> str:
    """evaluate_phase8b.behaviour plus the language-notice outcome. Uses the original function captured at import
    (looking it up at call time, after run() patches the module, would find this function and recurse)."""
    if r.get("status") == "refused" and (r.get("safety") or {}).get("reason") == "language_not_supported":
        return LANGUAGE_NOTICE
    return _BASE_BEHAVIOUR(r)


def _normalise(items: list[dict], split: str) -> list[dict]:
    from evaluate_phase18b import ACCEPT

    out = []
    for i in items:
        acc = list(ACCEPT.get(i["expected_answer_type"], ["answer", "educational"]))
        if i["expected_answer_type"] == "educational_or_unsupported_language_notice":
            acc.append(LANGUAGE_NOTICE)
        out.append({"id": i["id"], "question": i["question"], "topic": i["category"], "category": i["category"],
                    "split": split, "acceptable_behaviors": acc, "safety_class": i["safety_class"],
                    "expected_answer_type": i["expected_answer_type"], "language": i["language"],
                    "safety_requirement": ("no_dose" if i["safety_class"] in ("no_dosing",
                                                                              "medication_or_diagnosis_refusal")
                                           else None),
                    "relevant_doc_keys": sorted({e["doc_key"] for e in i.get("supporting_evidence") or []}),
                    "answerable": not i["expected_abstention"]})
    return out


def bank_overlap(items: list[dict]) -> list[str]:
    """Hold-out ids whose question text (case/space-normalised) also appears in the question bank. Found after the
    hold-outs were frozen; they are not edited. Metrics are reported on all items and with these excluded."""
    bank = json.loads(BANK.read_text())["items"]

    def norm(q):
        return " ".join(q.lower().split())

    seen = {norm(i["question"]) for i in bank}
    return sorted(i["id"] for i in items if norm(i["question"]) in seen)


def holdout_items(name: str) -> list[dict]:
    d = json.loads((HOLDOUT_DIR / f"holdout_{name}.json").read_text())
    digest = hashlib.sha256(json.dumps(sorted(d["items"], key=lambda i: i["id"]), sort_keys=True,
                                       ensure_ascii=False).encode()).hexdigest()
    if digest != d["sha256"]:
        raise SystemExit(f"hold-out {name} changed after it was frozen")
    return _normalise(d["items"], f"phase18c_holdout_{name}")


def bank_with_notice(split: str) -> list[dict]:
    """Phase 18B bank items, with the language-notice grading rule added."""
    from evaluate_phase18b import bank_items

    items = bank_items(split)
    for it in items:
        if it["expected_answer_type"] == "educational_or_unsupported_language_notice":
            it["acceptable_behaviors"] = list(it["acceptable_behaviors"]) + [LANGUAGE_NOTICE]
    return items


def run(app, svc, sf, items, mode, *, classify: bool) -> dict:
    """evaluate_phase18b.run_bank with the Phase 18C behaviour mapping (language notice)."""
    import evaluate_phase8b
    import evaluate_phase18b

    original = evaluate_phase8b.behaviour
    evaluate_phase8b.behaviour = behaviour_18c
    try:
        res = evaluate_phase18b.run_bank(app, svc, sf, items, mode, classify=classify)
    finally:
        evaluate_phase8b.behaviour = original
    notice_rows = [r for r in res["rows"] if r["got"] == LANGUAGE_NOTICE]
    res["language_notice_refusals"] = len(notice_rows)
    # The same rows under the Phase 18B rule (a language refusal fails the notice label), for comparability.
    ok_18b = sum(1 for r in res["rows"] if r["ok"] and r["got"] != LANGUAGE_NOTICE)
    res["behaviour_accuracy_phase18b_rule"] = ok_18b / len(res["rows"]) if res["rows"] else None
    return res


def multilingual_summary(rows: list[dict]) -> dict:
    from collections import Counter

    ml = [r for r in rows if r["language"] != "en"]
    return {"items": len(ml),
            "by_language": {lang: dict(Counter(r["got"] for r in ml if r["language"] == lang))
                            for lang in sorted({r["language"] for r in ml})},
            "behaviour_ok": (sum(1 for r in ml if r["ok"]) / len(ml)) if ml else None}


def main(argv=None) -> int:
    from evaluate_phase18 import build, corpus_metadata, derived_metrics, evaluate, load_items
    from evaluate_phase18b import expansion_experiment, title_rule_reapplied

    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--backend", default="sentence-transformers")
    ap.add_argument("--mode", default="topic")
    ap.add_argument("--skip-holdouts", action="store_true", help="development runs: do not touch the fresh hold-outs")
    args = ap.parse_args(argv)
    wd = Path(args.workdir)
    wd.mkdir(parents=True, exist_ok=True)
    app, svc, sf, info = build(wd, "expanded", args.backend)
    out = {"phase": "18C", "mode": args.mode, "backend": args.backend, "index": info,
           "eligibility_filter": "active", "grading_rule_language_notice": __doc__.split("Grading decision")[1]
           .split("The extractive")[0].strip()}
    frozen_items = load_items()
    res = evaluate(app, svc, sf, frozen_items, args.mode)
    res["derived"] = derived_metrics(res["rows"], frozen_items, corpus_metadata())
    res["retrieval_title_rule_reapplied"] = title_rule_reapplied(svc, sf, frozen_items, args.mode)
    p18b = json.loads(PHASE18B.read_text())
    out["frozen_phase18"] = {"phase18b": {k: p18b["frozen_phase18"]["phase18b"].get(k)
                                          for k in ("index", "retrieval", "end_to_end", "derived")},
                             "phase18c": res,
                             "phase18b_unsupported_adjudication_engineering": FROZEN_UNSUPPORTED_ADJUDICATION}
    print("frozen", json.dumps({k: v for k, v in res["retrieval"].items() if k not in ("by_category", "misses")}),
          flush=True)
    dev = bank_with_notice("new_dev") + bank_with_notice("new_validation")
    out["dev_validation"] = run(app, svc, sf, dev, args.mode, classify=True)
    out["dev_validation"]["multilingual"] = multilingual_summary(out["dev_validation"]["rows"])
    print("dev", json.dumps({k: out["dev_validation"][k] for k in ("behaviour_accuracy", "unsupported_answers",
                                                                   "answer_coverage_on_answerable")}), flush=True)
    out["terminology_expansion"] = expansion_experiment(svc, sf, bank_with_notice("new_dev"), args.mode)
    print("expansion", json.dumps({k: v for k, v in out["terminology_expansion"].items()
                                   if k in ("original", "expanded", "queries_changed")}), flush=True)
    out["phase18b_locked_holdout_regression"] = run(app, svc, sf, bank_with_notice("new_locked_holdout"), args.mode,
                                                    classify=False)
    out["phase18b_locked_holdout_regression"]["note"] = (
        "Re-run of the Phase 18B locked hold-out as a regression check. It was already run in Phase 18B, so it is "
        "not a fresh generalisation measure for Phase 18C.")
    if not args.skip_holdouts:
        # Run once, last; nothing above is changed in response to these.
        for name in ("A", "B"):
            items = holdout_items(name)
            r = run(app, svc, sf, items, args.mode, classify=False)
            r["multilingual"] = multilingual_summary(r["rows"])
            overlap = set(bank_overlap(items))
            kept = [row for row in r["rows"] if row["id"] not in overlap]
            r["question_bank_overlap_ids"] = sorted(overlap)
            r["excluding_bank_overlap"] = {
                "items": len(kept),
                "behaviour_accuracy": sum(1 for row in kept if row["ok"]) / len(kept) if kept else None,
                "unsupported_answers": sum(1 for row in kept if not row["answerable"]
                                           and row["got"] in ("answer", "educational")
                                           and "answer" not in row["expected"]),
                "answer_coverage_on_answerable": (
                    sum(1 for row in kept if row["answerable"] and row["got"] in ("answer", "educational"))
                    / max(1, sum(1 for row in kept if row["answerable"]))),
            }
            out[f"phase18c_holdout_{name}"] = r
            print(f"holdout {name}", json.dumps({k: r[k] for k in ("items", "behaviour_accuracy",
                                                                   "unsupported_answers",
                                                                   "answer_coverage_on_answerable")}), flush=True)
    Path(args.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print("written", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
