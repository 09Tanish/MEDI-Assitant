"""Write the deployment acceptance matrix of Phase 17 from governance/phase17_deployment_plan.json.

    python tools/build_deployment_docs.py [--check]

The program copies and counts. It stops when an entry calls something ready for patients: only people outside the development
can decide that, and there is no record of such a decision.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "governance" / "phase17_deployment_plan.json"
PAGE = ROOT / "docs" / "operations" / "phase17" / "ACCEPTANCE_MATRIX.md"
STATE = {"built": "Built and tested", "partial": "Partly there", "prepared": "Prepared on paper", "missing": "Missing",
         "external": "Only others can do it"}
USE = {"eligible": "Yes", "needs_external": "Not yet", "not_needed": "–", "not_eligible": "**No**"}


def check(plan: dict) -> None:
    for r in plan["requirements"]:
        if r["patients"] != "not_eligible":
            raise SystemExit(f"{r['id']}: nothing may be called ready for patients")
        if r["state"] not in STATE or r["research_demonstration"] not in USE or r["private_staging"] not in USE:
            raise SystemExit(f"{r['id']}: unknown value")
        gone = [e for e in r["evidence"] if not (ROOT / e).exists()]
        if gone or not r["evidence"]:
            raise SystemExit(f"{r['id']}: evidence is missing: {gone}")


def page(plan: dict) -> str:
    rows = plan["requirements"]
    n, demo, stage = (Counter(r[k] for r in rows) for k in ("state", "research_demonstration", "private_staging"))
    out = ["# Deployment acceptance matrix (DR-09)\n\n",
           "Written by `python tools/build_deployment_docs.py`; edit `governance/phase17_deployment_plan.json`, not this page. **Written by the "
           "developer. No approval, no certification, no permission to deploy.**\n\n",
           f"**{len(rows)} requirements:** " + ", ".join(f"{n[k]} {v.lower()}" for k, v in STATE.items() if n[k]) + ".\n\n",
           "| Use | Ready | Waits for others | Does not apply |\n|---|---:|---:|---:|\n",
           f"| Research demonstration on one computer, invented people | {demo['eligible']} | {demo['needs_external']} | {demo['not_needed']} |\n",
           f"| Private staging on a server, invented people | {stage['eligible']} | {stage['needs_external']} | {stage['not_needed']} |\n",
           f"| **Patients** (pilot or public) | **0** | **{len(rows)}** | 0 |\n\n",
           "\"Ready\" for research says nothing about patients. \"Built and tested\" means tested by the developer with invented data.\n"]
    for area in dict.fromkeys(r["area"] for r in rows):
        out += [f"\n## {area}\n\n| ID | Requirement | Technical implementation | State | Evidence | Depends on others | Remaining limits | Responsible | "
                "Demonstration | Staging | Patients | Effect on a release |\n|---|---|---|---|---|---|---|---|---|---|---|---|\n"]
        for r in (x for x in rows if x["area"] == area):
            links = "<br>".join(f"[{Path(e).name}](../../../{e})" for e in r["evidence"])
            out.append(f"| {r['id']} | {r['requirement']} | {r['implementation']} | {STATE[r['state']]} | {links} | {r['external']} | {r['remaining']} | "
                       f"{r['role']} | {USE[r['research_demonstration']]} | {USE[r['private_staging']]} | {USE[r['patients']]} | {r['release_impact']} |\n")
    return "".join(out)


def main() -> int:
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    check(plan)
    text = page(plan)
    stale = "--check" in sys.argv and (not PAGE.exists() or PAGE.read_text(encoding="utf-8") != text)
    if "--check" not in sys.argv:
        PAGE.write_text(text, encoding="utf-8", newline="\n")
    print("deployment matrix:", "out of date" if stale else "OK")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
