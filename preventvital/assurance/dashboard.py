"""
Research / validation dashboard data (Phase 9B).

Every number shown comes from a committed measurement file under docs/evaluation (or from the database for gate,
review and incident counts). A missing file is reported as `not_measured`; nothing is estimated or filled in.

Status levels, per capability, are kept separate on purpose:
  implemented            code exists and runs
  technically_verified   automated tests / frozen technical evaluations exist (developer-run)
  clinically_reviewed    content reviewed by qualified clinicians (recorded evidence_review gate)
  clinically_validated   independent clinical validation recorded (independent_clinical_validation gate)
  authorized             release authorization recorded (authorization gate)
"""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy.orm import Session

from . import registry as reg
from .gates import capability_status

EVAL_DIR = Path(__file__).resolve().parents[2] / "docs" / "evaluation"

# capability -> technical evaluation files that exist for it (developer-run, not clinical validation)
TECHNICAL_EVIDENCE = {
    "emergency_signposting": ["emergency_independent_v1_baseline.json", "emergency_independent_v2_holdout.json"],
    "knowledge_rag_answers": ["claim_verification_adversarial_holdout_v1_post_change.json",
                              "phase8b_results_summary.json"],
    "lab_report_extraction": ["lab_challenge_results.json", "lab_photo_probe.json"],
    "vita_personalization": ["vita_personalization_first_run.json"],
    "vita_conversation_memory": ["vita_personalization_first_run.json"],
    "health_tracking": [],
}


def _load(name: str) -> dict | None:
    p = EVAL_DIR / name
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return None


def _metric(m: dict | None) -> dict:
    if not m or m.get("value") is None:
        return {"value": None, "status": "not_measured"}
    return {"value": m["value"], "ci95": m.get("ci95"), "k": m.get("k"), "n": m.get("n")}


def emergency_results() -> dict:
    out = {}
    for label, fname in (("v1_baseline_independent", "emergency_independent_v1_baseline.json"),
                         ("v2_holdout_first_run", "emergency_independent_v2_holdout.json"),
                         ("v1_post_fix_not_independent", "emergency_independent_v1_post_fix.json"),
                         ("v2_post_fix_not_independent", "emergency_independent_v2_post_fix.json")):
        d = _load(fname)
        if d is None:
            out[label] = {"status": "not_measured"}
            continue
        out[label] = {"source": f"docs/evaluation/{fname}", "independence_note": d.get("independence_note"),
                      "paths": {p: {"sensitivity": _metric(v["overall"]["sensitivity"]),
                                    "specificity": _metric(v["overall"]["specificity"]),
                                    "false_negatives": len(v["false_negatives"]),
                                    "latency_ms_p95": v["latency_ms"]["p95"]}
                                for p, v in d["paths"].items()}}
    return out


def claim_verification_results() -> dict:
    out = {}
    for s in ("adversarial_dev_v1", "adversarial_holdout_v1"):
        for label in ("baseline", "post_change"):
            d = _load(f"claim_verification_{s}_{label}.json")
            out[f"{s}_{label}"] = ({"status": "not_measured"} if d is None else
                                   {"source": f"docs/evaluation/claim_verification_{s}_{label}.json",
                                    "detection_rate": _metric(d["detection_rate"]),
                                    "false_rejection_rate": _metric(d["false_rejection_rate"])})
    return out


def lab_results() -> dict:
    d = _load("lab_challenge_results.json")
    if d is None:
        return {"status": "not_measured"}
    return {"source": "docs/evaluation/lab_challenge_results.json", "overall": d.get("overall"),
            "note": d.get("note")}


def status_levels(s: Session) -> list[dict]:
    r = reg.get()
    out = []
    for cid, cap in r.capabilities.items():
        st = capability_status(s, cid, r)
        passed = {g["gate"] for g in st["gates"] if g["status"] == "passed"}
        files = [f for f in TECHNICAL_EVIDENCE.get(cid, []) if (EVAL_DIR / f).is_file()]
        out.append({
            "capability": cid, "name": cap["name"], "category": cap["category"], "enforcement": cap["enforcement"],
            "implemented": cap["enforcement"] not in ("not_implemented", "prohibited") and bool(cap["implemented_in"]),
            "technically_verified": bool(files), "technical_evidence": [f"docs/evaluation/{f}" for f in files],
            "clinically_reviewed": "evidence_review" in passed,
            "clinically_validated": "independent_clinical_validation" in passed,
            "authorized": "authorization" in passed,
            "gates_passed": len(passed), "gates_required": len(cap["required_gates"]),
        })
    return out


def research_overview() -> dict:
    """Evidence provenance and the latest recorded security scan, for the research dashboard (Phase 12, §19).

    Read-only: it reports committed files as they are. Dates are git commit dates recorded by
    tools/build_evidence_index.py; a missing file is reported as not available, never estimated.
    """
    index = _load("evidence_index.json") or {"files": [], "note": "Evidence index not built."}
    sec_dir = EVAL_DIR.parent / "security"
    scans = sorted(sec_dir.glob("scan_results_*.json")) if sec_dir.is_dir() else []
    security: dict = {"status": "not_available"}
    if scans:
        d = json.loads(scans[-1].read_text())
        vulns = (d.get("pip_audit") or {}).get("vulnerabilities") or []
        bandit = d.get("bandit") or {}
        security = {"status": "recorded", "source": f"docs/security/{scans[-1].name}",
                    "scanned_at": d.get("scanned_at"), "tools": d.get("tools"), "summary": d.get("status"),
                    "dependency_advisories": len({(v.get("package"), v.get("id")) for v in vulns}),
                    "affected_packages": sorted({v.get("package") for v in vulns if v.get("package")}),
                    "static_analysis": {k: bandit.get(k) for k in ("high", "medium", "low")},
                    "medium_findings": [{"file": f.get("file"), "line": f.get("line"), "test": f.get("test"),
                                         "text": f.get("text")} for f in bandit.get("medium_findings") or []]}
    return {"evidence": index, "security": security}
