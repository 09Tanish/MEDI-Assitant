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
    return out


def main() -> None:
    p = problems()
    for x in p:
        print(x)
    print("traceability:", "OK" if not p else f"{len(p)} broken reference(s)")
    sys.exit(1 if p else 0)


if __name__ == "__main__":
    main()
