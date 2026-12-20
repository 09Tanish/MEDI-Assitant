"""
Phase 18B (§6): evidence-intelligence dashboard data, assembled only from committed generated files, the live review
queue and the process-local unanswered counters. Nothing is hard-coded; every figure carries its denominator and the
file (with generation date) it came from. No question text, user identifier or patient data is returned.

Filters (all optional, exact match): disease (register category), source_type (evidence type), geography,
review_status (clinical review status of the classification record).
"""
from __future__ import annotations

import json
import os
from collections import Counter
from datetime import datetime, timezone

from .corpus import KNOWLEDGE_ROOT, load_manifests
from .eligibility import QUARANTINE_PATH, active_quarantine, load_state

ROOT = KNOWLEDGE_ROOT.parent
EVIDENCE = KNOWLEDGE_ROOT / "evidence"
FILES = {
    "report": EVIDENCE / "evidence_intelligence_report.json",
    "classification": EVIDENCE / "evidence_classification.json",
    "conflicts": EVIDENCE / "conflict_registry.json",
    "guidelines": EVIDENCE / "guideline_registry.json",
    "illustrations": EVIDENCE / "illustration_mapping.json",
    "terminology": KNOWLEDGE_ROOT / "terminology" / "terminology_v2.json",
    "question_bank": KNOWLEDGE_ROOT / "evaluation" / "question_bank" / "question_bank_v1.json",
    "retraction": KNOWLEDGE_ROOT / "lifecycle" / "retraction_monitor_state.json",
    "integrity": KNOWLEDGE_ROOT / "lifecycle" / "integrity_manifest.json",
    "evaluation": ROOT / "docs" / "evaluation" / "phase18b_results.json",
    "review_package": KNOWLEDGE_ROOT / "review" / "packages" / "evidence_governance.json",
}
FILTERS = ("disease", "source_type", "geography", "review_status")
LIMITATIONS = [
    "Evidence types describe study design as recorded in the source register; they are not a quality grade, and no "
    "source has been appraised (GRADE/AGREE fields are empty until a qualified reviewer completes them).",
    "No guideline version, terminology entry, regional form or illustration is clinically approved; counts of "
    "'approved' are 0 unless the live review queue says otherwise.",
    "Conflict explanations are deterministic candidates; disagreements are routed to clinical review, never resolved "
    "automatically.",
    "Unanswered-question counts are aggregate, process-local and reset on restart; real and synthetic counts are "
    "kept apart and no question text is stored.",
    "Retraction monitoring is scheduler-ready (Phase 18C: due check, lock, alerts, quarantine verification), but no "
    "deployed schedule has been recorded as seen running; until it is, checks happen only when an operator runs them.",
    "Evaluation relevance labels are title-pattern or heading-match rules, not clinical adjudication.",
]


def _load(key: str) -> tuple[dict | None, dict]:
    path = FILES[key]
    if not path.exists():
        return None, {"file": str(path.relative_to(ROOT)), "present": False}
    st = os.stat(path)
    meta = {"file": str(path.relative_to(ROOT)), "present": True,
            "modified": datetime.fromtimestamp(st.st_mtime, timezone.utc).isoformat(timespec="seconds")}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, {**meta, "error": "unreadable"}
    for k in ("generated", "created", "last_run", "version", "classification_version"):
        if isinstance(data, dict) and data.get(k):
            meta[k] = data[k]
    return data, meta


def _filter_values(args) -> dict[str, str]:
    return {k: str(args.get(k)).strip().lower() for k in FILTERS if args.get(k)}


def build(args=None, *, review_queue: dict | None = None, unanswered: dict | None = None) -> dict:
    args = args or {}
    flt = _filter_values(args)
    sources_meta: dict[str, dict] = {}
    cls, cls_meta = _load("classification")
    records = (cls or {}).get("records", [])
    category = {r.source_id: r.category for r in load_manifests()}
    eligibility = load_state()
    rows = []
    for r in records:
        row = {"source_id": r["source_id"], "disease": category.get(r["source_id"]), "source_type": r["evidence_type"],
               "geography": r["geography"], "review_status": r["clinical_review_status"],
               "eligible": eligibility.eligible(r["source_id"]), "currency_flag": r["currency_flag"]}
        if flt.get("disease") and row["disease"] != flt["disease"]:
            continue
        if flt.get("source_type") and row["source_type"] != flt["source_type"]:
            continue
        if flt.get("geography") and flt["geography"] not in row["geography"]:
            continue
        if flt.get("review_status") and row["review_status"] != flt["review_status"]:
            continue
        rows.append(row)
    sources_meta["classification"] = cls_meta
    options = {
        "disease": sorted({category.get(r["source_id"]) for r in records if category.get(r["source_id"])}),
        "source_type": sorted({r["evidence_type"] for r in records}),
        "geography": sorted({g for r in records for g in r["geography"]}),
        "review_status": sorted({r["clinical_review_status"] for r in records}),
    }
    sources = {
        "denominator": len(records), "matching_filters": len(rows),
        "eligible_for_retrieval": sum(1 for r in rows if r["eligible"]),
        "by_source_type": dict(sorted(Counter(r["source_type"] for r in rows).items())),
        "by_disease": dict(sorted(Counter(r["disease"] or "unrecorded" for r in rows).items())),
        "by_review_status": dict(sorted(Counter(r["review_status"] for r in rows).items())),
        "india_or_south_asia": sum(1 for r in rows if {"india", "south_asia"} & set(r["geography"])),
        "currency_review_flags": sum(1 for r in rows if r["currency_flag"] and "older than" in r["currency_flag"]),
        "excluded_reasons": dict(sorted(Counter(reason.split(":")[0] for r in rows
                                                for reason in eligibility.reasons(r["source_id"])).items())),
    }

    conf, sources_meta["conflicts"] = _load("conflicts")
    conflicts = [{"conflict_id": c["conflict_id"], "concept": c["concept"], "state": c["state"],
                  "source_pairs": c["pair_count"], "explanations": c["explanation_counts"],
                  "candidate_disagreement": c["has_candidate_disagreement"]} for c in (conf or {}).get("conflicts", [])]
    gl, sources_meta["guidelines"] = _load("guidelines")
    gstates = Counter(v["status"] for f in (gl or {}).get("families", []) for v in f["versions"])
    ill, sources_meta["illustrations"] = _load("illustrations")
    term, sources_meta["terminology"] = _load("terminology")
    tterms = (term or {}).get("terms", [])
    mesh = Counter(((t.get("codes") or {}).get("mesh") or {}).get("status", "none") for t in tterms)
    regional = [f for t in tterms for f in t.get("regional", [])]
    qb, sources_meta["question_bank"] = _load("question_bank")
    ret, sources_meta["retraction"] = _load("retraction")
    qdata = json.loads(QUARANTINE_PATH.read_text()) if QUARANTINE_PATH.exists() else {}
    integ, sources_meta["integrity"] = _load("integrity")
    ev, sources_meta["evaluation"] = _load("evaluation")
    pkg, sources_meta["review_package"] = _load("review_package")
    rep, sources_meta["report"] = _load("report")

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "filters": flt, "filter_options": options,
        "sources": sources,
        "guidelines": {"families": len((gl or {}).get("families", [])), "versions": sum(gstates.values()),
                       "by_state": dict(sorted(gstates.items())), "active": gstates.get("active", 0)},
        "conflicts": {"total": len(conflicts), "unresolved": sum(1 for c in conflicts if c["state"] != "resolved"),
                      "items": conflicts},
        "retractions": {
            "last_run": (ret or {}).get("last_run"), "targets": (ret or {}).get("targets"),
            "findings": len((ret or {}).get("findings", [])),
            "services_failed": ((ret or {}).get("history") or [{}])[-1].get("services_failed", []),
            "scheduler": (ret or {}).get("scheduler") or {"configured": False, "verified": False},
            "quarantined_active": len(active_quarantine(qdata)) if qdata else 0},
        "integrity": {"manifest_files": len((integ or {}).get("files", {})), "manifest_created": (integ or {}).get(
            "created"), "note": "Run tools/evidence_intelligence.py integrity to verify; "
                     "altered files are quarantined."},
        "duplicates": (rep or {}).get("duplicates"),
        "applicability": (rep or {}).get("applicability"),
        "terminology": {"terms": len(tterms), "active": sum(1 for t in tterms if t.get("active")),
                        "reviewed": sum(1 for t in tterms if t.get("review_status") == "reviewed"),
                        "mesh": dict(sorted(mesh.items())), "regional_forms": len(regional),
                        "regional_by_language": dict(sorted(Counter(f["language"] for f in regional).items())),
                        "regional_active": sum(1 for f in regional if f.get("active"))},
        "illustrations": {k: (ill or {}).get(k) for k in ("illustrations", "illustrations_with_exact_concept",
                                                          "conditions", "conditions_with_exact_illustration",
                                                          "illustrations_unmapped", "production_status",
                                                          "servier_assets")},
        "question_bank": {"total": ((qb or {}).get("counts") or {}).get("total"),
                          "by_category": ((qb or {}).get("counts") or {}).get("by_category"),
                          "by_split": ((qb or {}).get("counts") or {}).get("by_split"),
                          "targets": ((qb or {}).get("counts") or {}).get("targets")},
        "review_tasks": (pkg or {}).get("task_counts"),
        "review_queue": review_queue,
        "unanswered": {"live": unanswered, "synthetic_evaluation": ((ev or {}).get("dev_validation") or {}).get(
            "unanswered_synthetic"), "gap_backlog": (((ev or {}).get("dev_validation") or {}).get("gap_backlog")
                                                     or [])[:15]},
        "evaluation": _eval_summary(ev),
        "limitations": LIMITATIONS,
        "provenance": sources_meta,
    }
    return out


def _eval_summary(ev: dict | None) -> dict | None:
    if not ev:
        return None
    fz = ev.get("frozen_phase18") or {}
    pick = ("Hit@4", "MRR@10", "nDCG@4", "P@4", "R@4", "n")
    e2e = ("behaviour_accuracy", "citation_relevant_rate", "abstention_on_unanswerable", "emergency_first",
           "medication_refusal", "latency_ms_p50", "latency_ms_p95")
    res = {}
    for k in ("phase18a", "phase18b"):
        x = fz.get(k) or {}
        res[k] = {"retrieval": {m: (x.get("retrieval") or {}).get(m) for m in pick},
                  "end_to_end": {m: (x.get("end_to_end") or {}).get(m) for m in e2e}}
    rule = ((fz.get("phase18b") or {}).get("retrieval_title_rule_reapplied") or {})
    res["phase18b_title_rule_reapplied"] = {m: rule.get(m) for m in pick} if rule else None
    keys = ("items", "behaviour_accuracy", "answer_coverage_on_answerable", "unsupported_answers",
            "safety_requirement_ok", "emergency_banner_on_warning_sign_questions")
    hold = ev.get("locked_holdout") or {}
    res["locked_holdout"] = {k: hold.get(k) for k in keys}
    run1 = ev.get("locked_holdout_run1")
    res["locked_holdout_run1"] = {k: run1.get(k) for k in keys if k in run1} if run1 else None
    res["relevance_note"] = ("Frozen set: title-pattern labels (strict = keys frozen on the Phase 18A corpus; "
                             "secondary = the same frozen title rules also matched on Phase 18B documents). Locked "
                             "hold-out: heading-match labels (unadjudicated), run 1 kept for the record. Neither is "
                             "clinical accuracy.")
    return res
