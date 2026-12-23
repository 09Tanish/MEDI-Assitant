#!/usr/bin/env python3
"""
Phase 24 (SEC-05, SEC-17): dependency audit against the reviewed advisory list, and a CycloneDX SBOM.

    python tools/check_advisories.py [--sbom FILE]     needs pip-audit on PATH and network access

Exit code 1 for an advisory that is not listed, a listed advisory that now has a fixed release, or an entry past its
review date. Exit code 2 when the audit itself could not run: a missing audit is never reported as a clean one.
"""
from __future__ import annotations

import argparse
import json
import subprocess   # nosec B404 - fixed command
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACCEPTED = ROOT / "governance/security/accepted_advisories.json"
LOCK = ["-r", str(ROOT / "requirements.lock"), "--require-hashes", "--disable-pip", "--progress-spinner", "off"]


def problems(audit: dict, accepted: dict, today: date) -> list[str]:
    out, listed = [], {}
    for a in accepted["advisories"]:
        for i in a["ids"]:
            listed[(a["package"], i)] = a
    for dep in audit["dependencies"]:
        for v in dep.get("vulns", []):
            ids = {v["id"], *v.get("aliases", [])}
            entry = next((listed[(dep["name"].lower(), i)] for i in ids if (dep["name"].lower(), i) in listed), None)
            label = f"{dep['name']} {dep.get('version')} {sorted(ids)}"
            if entry is None:
                out.append(f"not reviewed: {label}")
            elif v.get("fix_versions"):
                out.append(f"a fixed release exists, upgrade to {v['fix_versions']}: {label}")
            elif date.fromisoformat(entry["review_by"]) < today:
                out.append(f"review date passed ({entry['review_by']}): {label}")
    return sorted(set(out))


def _run(fmt: str) -> str:
    r = subprocess.run(["pip-audit", *LOCK, "-f", fmt], capture_output=True, text=True)   # nosec B603 B607
    if r.returncode not in (0, 1) or not r.stdout.strip():
        print(r.stderr[-2000:], file=sys.stderr)
        raise SystemExit(2)
    return r.stdout


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sbom")
    args = ap.parse_args()
    if args.sbom:
        Path(args.sbom).write_text(_run("cyclonedx-json"))
    audit = json.loads(_run("json"))
    bad = problems(audit, json.loads(ACCEPTED.read_text()), date.today())
    n = sum(len(d.get("vulns", [])) for d in audit["dependencies"])
    print(f"{len(audit['dependencies'])} packages, {n} advisory entries, {len(bad)} need action")
    print("\n".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
