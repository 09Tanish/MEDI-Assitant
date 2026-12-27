"""Write the milestone matrix of the lifecycle assessment (R06) from governance/lifecycle_assessment.json and the registers.

    python tools/build_lifecycle_docs.py [--check]

The program counts and links. It stops when a milestone is called complete, when an open audit problem belongs to no milestone, or when a
milestone counts as built although the register holds a problem that the developer could solve alone.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "quality" / "lifecycle" / "MILESTONE_MATRIX.md"
STATE = {"built": "Built", "built_with_gaps": "Built, with gaps", "prepared": "Papers only"}
MILESTONES = [*map(str, range(9)), "8B", "9", "9B", *map(str, range(10, 26))]


def _load(path: str):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def open_problems() -> dict[str, dict]:
    return {f["id"]: f for f in _load("docs/audit/findings.json")["findings"] if f["status"] == "in_progress"}


def weaknesses_of(phase: str) -> list[str]:
    """Open weaknesses that the register assigns to a phase. The gate before phase 20 belongs to phase 13."""
    return [w["id"] for w in _load("governance/weaknesses.json")["weaknesses"] if w["status"] != "closed"
            and any(a.get("phase") == phase or ("gate" in a and phase == "13") for a in w["assigned"])]


def check(data: dict) -> None:
    rows, problems = data["milestones"], open_problems()
    if [r["id"] for r in rows] != MILESTONES:
        raise SystemExit("the 28 milestones of the roadmap are not all there, once and in order")
    if data["complete"]:
        raise SystemExit("nothing may be called complete here")
    if set(data["open_problems"]) != set(problems):
        raise SystemExit(f"open audit problems without a milestone, or the reverse: {set(data['open_problems']) ^ set(problems)}")
    for r in rows:
        paths = [r["record"], *r["tests"], *([r["owner_acceptance"]] if r["owner_acceptance"] else [])]
        gone = [p for p in paths if not (ROOT / p).exists()]
        if gone or r["state"] not in STATE or not r["tests"]:
            raise SystemExit(f"{r['id']}: unknown state or missing evidence: {gone}")
        own = [p for p, at in data["open_problems"].items() if r["id"] in at and not problems[p]["external_review"]]
        if (r["state"] == "built") == bool(r["gaps"]) or (r["state"] == "built" and own):
            raise SystemExit(f"{r['id']}: state and gaps do not agree: {r['gaps']} {own}")
        if (r["state"] == "prepared") != (r["id"] in ("14", "15", "16", "17")):
            raise SystemExit(f"{r['id']}: only 14 to 17 are papers")


def figures() -> dict[str, int]:
    """The numbers that reports quote, counted from the registers."""
    findings = _load("docs/audit/findings.json")["findings"]
    capabilities = _load("governance/capabilities.json")["capabilities"]
    chat = _load("database/medical_knowledge.json")
    retired = {x["source_id"] for x in _load("knowledge/lifecycle/retired.json")["retired"]}
    library = [p for p in (ROOT / "knowledge/corpus").rglob("*.json") if p.name.split("--", 1)[0] not in retired]
    entries = sum(len(chat[k]) for k in ("conditions", "medications", "first_aid", "glossary", "faqs", "health_tips"))
    return {
        "weaknesses": sum(w["status"] != "closed" for w in _load("governance/weaknesses.json")["weaknesses"]),
        "hazards": sum(h["status"] == "open" for h in _load("governance/hazards.json")["hazards"]),
        "hazard_candidates": len(_load("governance/phase14_validation_plan.json")["hazard_candidates"]),
        "audit_problems": sum(f["priority"] != "S" for f in findings),
        "audit_target_met": sum(f["status"] == "remediated_pending_review" for f in findings),
        "audit_open": len(open_problems()),
        "requirements": len(_load("governance/requirements.json")["requirements"]),
        "regulatory_blockers": sum(b["status"] == "open" for b in _load("governance/phase16_regulatory_plan.json")["blockers"]),
        "pilot_prerequisites_met": sum(p["met"] for p in _load("governance/phase15_pilot_plan.json")["prerequisites"]),
        "locked_functions": sum(c["enforcement"] == "runtime_release_gate" for c in capabilities),
        "library_documents": len(library),
        "chat_entries": entries,
        "pictures": len(_load("frontend/src/illustrations/registry.json")["assets"]),
    }


def page(data: dict) -> str:
    rows, n, f = data["milestones"], Counter(r["state"] for r in data["milestones"]), figures()

    def link(path: str) -> str:
        return f"[{Path(path).name}](../../../{path})"

    out = ["# Matrix of the 28 milestones (R06)\n\n",
           "Written by `python tools/build_lifecycle_docs.py`; edit `governance/lifecycle_assessment.json`, not this page. **Written by the developer. "
           "No approval.**\n\n| State | Milestones | Meaning |\n|---|---:|---|\n",
           *(f"| {STATE[s]} | {n[s]} | {text} |\n" for s, text in data["states"].items()),
           "| **Complete** | **0** | " + "; ".join(data["complete_needs"]) + " |\n\n",
           "\"Weaknesses\" and \"audit problems\" are the open ones that the registers give to the milestone. One can stand at several milestones. "
           "Emergency figures: [register](../../evaluation/EMERGENCY_FIGURES.md).\n\n",
           "| Milestone | State | Gaps | Needs others | Weaknesses | Audit problems | Owner's conditional acceptance | Record | Tests |\n",
           "|---|---|---|---|---|---|---|---|---|\n"]
    for r in rows:
        found = [p for p, at in data["open_problems"].items() if r["id"] in at]
        accepted = link(r["owner_acceptance"]) + (" (papers)" if r["state"] == "prepared" else "") if r["owner_acceptance"] else "None of its own"
        out.append(f"| **{r['id']}** {r['name']} | {STATE[r['state']]} | {'<br>'.join(r['gaps']) or '–'} | {r['needs_others']} | "
                   f"{', '.join(weaknesses_of(r['id'])) or '–'} | {', '.join(found) or '–'} | {accepted} | {link(r['record'])} | "
                   f"{'<br>'.join(f'`{t}`' for t in r['tests'])} |\n")
    out += ["\n## Figures counted from the registers\n\n| Figure | Count |\n|---|---:|\n",
            *(f"| {re.sub('_', ' ', k).capitalize()} | {v:,} |\n" for k, v in f.items())]
    return "".join(out)


def main() -> int:
    data = _load("governance/lifecycle_assessment.json")
    check(data)
    text = page(data)
    stale = "--check" in sys.argv and (not PAGE.exists() or PAGE.read_text(encoding="utf-8") != text)
    if "--check" not in sys.argv:
        PAGE.parent.mkdir(exist_ok=True)
        PAGE.write_text(text, encoding="utf-8", newline="\n")
    print("milestone matrix:", "out of date" if stale else "OK")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
