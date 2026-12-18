"""
Requirements traceability check (Phase 9B).

Verifies that every reference in governance/requirements.json, hazards.json and claims.json resolves:
implementation files exist, every verification test (`path::test_name`) exists as a test function, hazard controls
and verification paths exist, and claim evidence that names a repository path exists. Exit 1 on any broken link.

    python tools/check_traceability.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GOV = ROOT / "governance"


def _test_exists(ref: str) -> bool:
    path, _, name = ref.partition("::")
    p = ROOT / path
    if not p.exists():
        return False
    if not name:
        return True
    return re.search(rf"^def {re.escape(name)}\(", p.read_text(encoding="utf-8"), re.M) is not None


def problems() -> list[str]:
    out = []
    reqs = json.loads((GOV / "requirements.json").read_text())["requirements"]
    for r in reqs:
        for f in r["implementation"]:
            if not (ROOT / f).exists():
                out.append(f"{r['id']}: implementation file missing: {f}")
        if not r["verification"]:
            out.append(f"{r['id']}: no verification")
        for t in r["verification"]:
            if not _test_exists(t):
                out.append(f"{r['id']}: verification test missing: {t}")
    for h in json.loads((GOV / "hazards.json").read_text())["hazards"]:
        for c in h["existing_controls"]:
            if not (ROOT / c["ref"]).exists():
                out.append(f"{h['id']}: control reference missing: {c['ref']}")
        for v in h["verification"]:
            if not _test_exists(v):
                out.append(f"{h['id']}: verification missing: {v}")
    for c in json.loads((GOV / "claims.json").read_text())["claims"]:
        for e in c.get("evidence", []):
            path = e.split(" ")[0]
            if "/" in path and not (ROOT / path).exists():
                out.append(f"{c['id']}: evidence path missing: {path}")
    out += weakness_problems()
    return out


WEAKNESS_FIELDS = ("id", "original_finding", "source_evidence", "severity", "assigned", "responsible_roles",
                   "dependencies", "required_implementation", "acceptance_criteria", "verification_method", "status",
                   "residual_risk", "closure_evidence")
ROADMAP_PHASES = {str(n) for n in range(14, 26)}
GATES = {"before Phase 20"}


def weakness_problems(doc: dict | None = None) -> list[str]:
    """Rules for governance/weaknesses.json (Master Roadmap V3.1). A weakness closes only on evidence, never because
    its assigned phase finished; it is assigned only to existing phases 14-25 or the pre-Phase 20 gate."""
    d = doc if doc is not None else json.loads((GOV / "weaknesses.json").read_text(encoding="utf-8"))
    out, seen = [], set()
    hazard_ids = {h["id"] for h in json.loads((GOV / "hazards.json").read_text())["hazards"]}
    for w in d["weaknesses"]:
        wid = w.get("id", "?")
        if wid in seen:
            out.append(f"{wid}: duplicate id")
        seen.add(wid)
        for f in WEAKNESS_FIELDS:
            if f not in w:
                out.append(f"{wid}: missing field {f}")
        if w.get("severity") not in ("critical", "high", "medium", "low"):
            out.append(f"{wid}: invalid severity")
        if w.get("status") not in d["status_values"]:
            out.append(f"{wid}: invalid status")
        for a in w.get("assigned", []):
            if a.get("phase") not in ROADMAP_PHASES and a.get("gate") not in GATES:
                out.append(f"{wid}: assigned to an unknown phase or gate: {a}")
        if not w.get("assigned"):
            out.append(f"{wid}: not assigned")
        for f in ("source_evidence", "responsible_roles", "acceptance_criteria"):
            if not w.get(f):
                out.append(f"{wid}: empty {f}")
        for p in w.get("source_evidence", []):
            if not (ROOT / p).exists():
                out.append(f"{wid}: source evidence missing: {p}")
        for h in w.get("related_hazards", []):
            if h not in hazard_ids:
                out.append(f"{wid}: unknown hazard {h}")
        ev = w.get("closure_evidence", [])
        if w.get("status") in ("closed", "remediated_pending_verification"):
            if not ev:
                out.append(f"{wid}: {w['status']} without closure evidence")
            for e in ev:
                if not (ROOT / e.get("path", "")).is_file():
                    out.append(f"{wid}: closure evidence missing: {e.get('path')}")
                if w["status"] == "closed" and not (e.get("verified_by") and e.get("date")):
                    out.append(f"{wid}: closed without a named verifier and date")
        elif ev:
            out.append(f"{wid}: closure evidence recorded but status is {w.get('status')}")
    return out


def main() -> None:
    p = problems()
    for x in p:
        print(x)
    print("traceability:", "OK" if not p else f"{len(p)} broken reference(s)")
    sys.exit(1 if p else 0)


if __name__ == "__main__":
    main()
