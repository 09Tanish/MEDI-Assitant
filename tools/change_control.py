"""
Model and knowledge change control (Phase 9B).

Fingerprints every safety-critical artifact (emergency detection, safety and claim-verification code, prompts and
LLM/embedding settings, lab parsing, clinical governance and release gates, health catalogue and calculations,
governance registries and frozen evaluation sets) and compares them with governance/change_control_baseline.json.

    python tools/change_control.py --check
        exit 1 if any tracked artifact differs from the baseline without a change record (run in CI)
    python tools/change_control.py --record CHG-YYYY-NNN --summary "..." --rationale "..." \\
           --regression "tests/... ; docs/evaluation/..." [--hazards HAZ-001,HAZ-005]
        accept the current fingerprints and append a change record listing exactly what changed, with the previous
        fingerprints kept for rollback

A record is a developer's declaration that regression evidence exists; its approval status starts as
`pending_review` and is changed only by an accountable reviewer [CLINICAL]. Rollback = revert the commit that changed
the artifacts (the record shows the previous fingerprints) and re-run the regression evidence listed.
There is no automatic retraining or self-modification anywhere in PreventVital.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "governance" / "change_control_baseline.json"

TRACKED = [
    "medical_safety/emergency_rules.py",       # SEP-2: moved from chatbot/emergency_detector.py
    "medical_safety/text.py",                  # the normaliser every rule reads through
    "medical_safety/refusals.py",              # Phase 13: dosage and medication refusal patterns (HAZ-016)
    "medical_safety/replies.py",               # emergency texts, refusals, what generated text must not contain
    "medical_safety/topics.py",                # finds the names a refusal quotes and the first-aid entry
    "medical_safety/part.py",                  # the one interface of both applications
    "chatbot/emergency_detector.py",
    "chatbot/response_generator.py",
    "chatbot/engine.py",
    "preventvital/knowledge/safety.py",
    "preventvital/knowledge/emergency.py",
    "preventvital/knowledge/regional_cues.py",       # audit package 1: Hindi/Telugu crisis and emergency wording (HAZ-017)
    "preventvital/knowledge/emergency_semantic.py",
    "preventvital/knowledge/emergency_examples.json",
    "preventvital/knowledge/emergency_model.py",
    "preventvital/knowledge/emergency_model.json",   # the pinned model and its checksums (HAZ-070)
    "deploy/entrypoint.sh",
    "evaluation/emergency_safety/holdout_v1.manifest.json",
    "evaluation/emergency_safety/holdout_v2.manifest.json",
    "evaluation/emergency_safety/holdout_v3.manifest.json",
    "preventvital/knowledge/multilingual.py",
    "preventvital/knowledge/answer.py",
    "preventvital/knowledge/claim_checks.py",
    "preventvital/knowledge/passages.py",            # VITA remediation: which passage may answer a question
    "preventvital/knowledge/phrasing.py",            # greetings and spelling repair; must never hide an emergency (HAZ-001)
    "preventvital/local_only.py",                    # IR-06: a development server answers only on its own computer
    "preventvital/knowledge/llm.py",
    "preventvital/knowledge/cardiac_arrest.py",
    "preventvital/knowledge/retrieval.py",
    "preventvital/knowledge/embeddings.py",
    "preventvital/config.py",
    "preventvital/server.py",                   # SEP-3: no start without the shared decision
    "medibot_app.py",                          # SEP-3: MediBot's addresses, from app.py
    "medibot_settings.py",
    "preventvital/data_access.py",  # SEP-4: the rights of MediBot's database role
    "governance/database_access.json",
    "preventvital/labs/parser.py",
    "preventvital/labs/normalize.py",
    "preventvital/labs/catalogue.py",
    "preventvital/labs/service.py",           # Phase 12: confirmation stores the full printed range (HAZ-035)
    "preventvital/interpretation/service.py",  # Phase 12: deterministic report summary (REQ-041)
    "tools/illustrations.py",                  # Phase 12: illustration licence rules and SVG sanitizer (HAZ-036)
    "preventvital/clinical/governance.py",
    "preventvital/clinical/service.py",
    "preventvital/clinical/immutability.py",
    "preventvital/core/approvals.py",           # Audit package 6: one rule for the age of an approval
    "preventvital/core/keystore.py",
    "preventvital/chatmemory/store.py",
    "preventvital/privacy/ledger.py",
    "preventvital/assurance/gates.py",
    "preventvital/assurance/dual_review.py",    # RB-2: two independent, verified reviewers for one exact content
    "preventvital/assurance/access.py",         # RB-3: the class of every API route
    "preventvital/assurance/suspension.py",     # the emergency stop
    "preventvital/knowledge/content_policy.py",
    "preventvital/core/release.py",
    "preventvital/pilot/service.py",
    "governance/pilot_eligibility.json",
    "preventvital/assurance/registry.py",
    "preventvital/health/catalogue.py",
    "preventvital/health/calculations.py",
    "preventvital/health/integration.py",       # Phase 10: clinical-input authorisation and own-record reads
    "preventvital/vita/service.py",
    "preventvital/vita/router.py",
    "preventvital/vita/generation.py",
    "preventvital/vita/context.py",
    "preventvital/vita/conversations.py",
    "preventvital/labs/files.py",               # Phase 10: photo uploads disabled
    "preventvital/labs/textract.py",
    "preventvital/ops.py",                      # Phase 13: readiness, outage replies, logs (HAZ-037, HAZ-040)
    "tools/backup.py",                          # Phase 13: encrypted backup and validated restore (HAZ-039)
    "preventvital/__init__.py",                 # Phase 13: production illustration policy (HAZ-036)
    "governance/vita_generation.json",
    "frontend/src/components/vita/EmergencyPanel.tsx",
    "preventvital/vita/tools.py",               # Phase 11: tool registry, authorisation and audit
    "preventvital/vita/verify.py",
    "preventvital/vita/orchestrator.py",
    "preventvital/vita/providers.py",
    "evaluation/vita_tools/manifest.json",
    "governance/intended_use.json",
    "governance/intended_use_medibot.json",
    "governance/gates.json",
    "governance/capabilities.json",
    "governance/claims.json",
    "governance/hazards.json",
    "governance/datasets.json",
    "governance/requirements.json",
    "evaluation/emergency/independent_v1.manifest.json",
    "evaluation/emergency/independent_v2.manifest.json",
    "evaluation/claim_verification/manifest.json",
    "preventvital/knowledge/eligibility.py",     # Phase 18B: retrieval eligibility filter, fails closed (HAZ-047)
    "preventvital/knowledge/conflicts.py",       # Phase 18B: conflict restriction of threshold answers (HAZ-045)
    "preventvital/knowledge/guidelines.py",      # Phase 18B: guideline versions never auto-activate
    "preventvital/knowledge/snapshots.py",       # Phase 18B: snapshot activation rechecks eligibility (HAZ-047)
    "preventvital/knowledge/integrity.py",       # Phase 18B: checksum manifest and quarantine
    "preventvital/knowledge/terminology_service.py",  # Phase 18B: reviewed-only expansion (HAZ-046)
    "preventvital/knowledge/retraction_monitor.py",   # Phase 18B: retraction quarantine
    "governance/weaknesses.json",                # Roadmap V3.1: weakness remediation register
]
_RECORD_ID = re.compile(r"^CHG-\d{4}-\d{3}$")


def fingerprints() -> dict[str, str]:
    out = {}
    for rel in TRACKED:
        p = ROOT / rel
        out[rel] = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "missing"
    return out


def load() -> dict:
    if not BASELINE.is_file():
        return {"artifacts": {}, "records": []}
    return json.loads(BASELINE.read_text(encoding="utf-8"))


def check(base: dict | None = None, current: dict | None = None) -> list[str]:
    base = base or load()
    current = current or fingerprints()
    problems = []
    for rel, digest in current.items():
        if digest == "missing":
            problems.append(f"tracked artifact missing: {rel}")
        elif base["artifacts"].get(rel) != digest:
            problems.append(f"changed without a change record: {rel}")
    for rel in set(base["artifacts"]) - set(current):
        problems.append(f"baseline lists an artifact that is no longer tracked: {rel}")
    for r in base["records"]:
        for field in ("change_id", "date", "summary", "rationale", "regression_evidence", "artifacts",
                      "approval_status"):
            if not r.get(field):
                problems.append(f"change record {r.get('change_id')}: missing {field}")
        if r.get("approval_status") not in ("pending_review", "approved", "rejected"):
            problems.append(f"change record {r.get('change_id')}: invalid approval_status")
    return problems


def record(change_id: str, summary: str, rationale: str, regression: str, hazards: list[str]) -> dict:
    if not _RECORD_ID.match(change_id):
        raise SystemExit("change id must look like CHG-2026-001")
    base = load()
    if any(r["change_id"] == change_id for r in base["records"]):
        raise SystemExit(f"{change_id} already exists")
    current = fingerprints()
    changed = {rel: {"previous": base["artifacts"].get(rel), "new": d} for rel, d in current.items()
               if base["artifacts"].get(rel) != d}
    if not changed:
        raise SystemExit("nothing changed; no record needed")
    if not regression.strip():
        raise SystemExit("--regression must name the regression evidence (tests and evaluation files)")
    rec = {"change_id": change_id, "date": date.today().isoformat(), "summary": summary, "rationale": rationale,
           "regression_evidence": [x.strip() for x in regression.split(";") if x.strip()], "hazards": hazards,
           "artifacts": changed, "approval_status": "pending_review", "approved_by": None}
    base["artifacts"] = current
    base["records"].append(rec)
    BASELINE.write_text(json.dumps(base, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return rec


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--record")
    ap.add_argument("--summary", default="")
    ap.add_argument("--rationale", default="")
    ap.add_argument("--regression", default="")
    ap.add_argument("--hazards", default="")
    a = ap.parse_args()
    if a.record:
        rec = record(a.record, a.summary, a.rationale, a.regression, [h for h in a.hazards.split(",") if h])
        print(f"recorded {rec['change_id']}: {len(rec['artifacts'])} artifact(s)")
        return
    problems = check()
    for p in problems:
        print(p)
    print("change control:", "OK" if not problems else f"{len(problems)} problem(s)")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
