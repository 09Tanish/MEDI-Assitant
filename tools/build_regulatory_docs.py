"""Write three pages of Phase 16 from the registers: the readiness matrix, the blockers and the map from intended use to evidence.

    python tools/build_regulatory_docs.py [--check]

Source: governance/phase16_regulatory_plan.json with the registers of capabilities, claims, hazards and studies. The program copies and
counts; it decides nothing, and it stops when an entry claims compliance or an authorization.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "regulatory" / "phase16"
HEAD = ("Written by `python tools/build_regulatory_docs.py`; edit the registers, not this page. **Prepared by the developer. Not legal advice, "
        "not a decision of an authority, no statement of compliance.** [LEGAL]\n\n")
KIND = {"binding": "Binding", "binding_from_2027_05": "Binding, main duties from May 2027", "guidance": "Guidance",
        "voluntary": "Voluntary standard", "contract": "Contract or licence"}
READ = {"original": "Read", "copy_amendments_not_checked": "Copy of 2017 read, amendments not", "not_readable": "Could not be opened",
        "list_only": "Only the publisher's list seen", "not_read": "Not read"}
APPLIES = {"applies": "Yes", "undecided": "Undecided", "applies_to_studies": "For studies", "only_if_joined": "If joined",
           "only_if_used": "If used", "not_today": "Not today"}
STATE = {"built": "Built and tested", "partial": "Partly there", "prepared": "Prepared on paper", "missing": "Missing", "blocked": "Blocked"}


def _load(name: str) -> dict:
    return json.loads((ROOT / "governance" / name).read_text(encoding="utf-8"))


def _link(path: str) -> str:
    target = f"../../{path[5:]}" if path.startswith("docs/") else f"../../../{path}"
    return f"[{Path(path).name}]({target.replace('../../regulatory/phase16/', '')})"


OWNER = {"preventvital": "PreventVital", "medibot": "MediBot", "both": "Both"}


def _check(plan: dict) -> None:
    for r in plan["requirements"]:
        if r["legal_compliance"] != "not_assessed" or r["authorization"] != "none":
            raise SystemExit(f"{r['id']}: compliance or authorization needs a document of a professional or authority, not this file")
        for path in r["existing_evidence"]:
            if not (ROOT / path).exists():
                raise SystemExit(f"{r['id']}: {path} does not exist")


def matrix(plan: dict) -> str:
    rows = plan["requirements"]
    out = ["# Regulatory readiness matrix (RG-08)\n\n", HEAD,
           "**Three different things.** *Engineering* says what the project has. *Legal compliance* needs a professional: **not assessed for any of the "
           f"{len(rows)} requirements.** *Authorization* needs an authority: **none exists.** \"Built\" therefore never means \"compliant\".\n\n",
           "| Engineering state | Number |\n|---|---:|\n"]
    out += [f"| {label} | {sum(r['engineering'] == key for r in rows)} |\n" for key, label in STATE.items()]
    out.append("\nPriority: P0 before any public use or pilot, P1 before a release, P2 later, P3 only in the named case.\n")
    for area in dict.fromkeys(r["area"] for r in rows):
        out += [f"\n## {area}\n\n", "| ID | Requirement | Source | Kind; text | Applies | Engineering | Evidence today | Missing | Who | Priority | Blocks |\n",
                "|---|---|---|---|---|---|---|---|---|---|---|\n"]
        for r in (x for x in rows if x["area"] == area):
            out.append(f"| {r['id']} | {r['requirement']} | {r['source']} | {KIND[r['kind']]}; {READ[r['text_read']].lower()} | {APPLIES[r['applicability']]} | "
                       f"{STATE[r['engineering']]} | {', '.join(map(_link, r['existing_evidence'])) or 'None'} | {r['missing_evidence']} | "
                       f"{r['specialist'].capitalize()} | {r['priority']} | {r['release_impact'].capitalize()} |\n")
    return "".join(out)


def blockers(plan: dict) -> str:
    rows = plan["blockers"]
    out = ["# Regulatory blockers\n\n", HEAD, f"**{sum(b['status'] == 'open' for b in rows)} of {len(rows)} open.** The developer cannot close any of them. "
           "None can be waived by a warning text.\n\n",
           "| ID | Blocker | Why | Closed when | Who | Blocks | Requirements | Earlier number |\n|---|---|---|---|---|---|---|---|\n"]
    out += [f"| {b['id']} | **{b['title']}** | {b['why']} | {b['closes_when']} | {b['specialist'].capitalize()} | {b['blocks'].capitalize()} | "
            f"{', '.join(b['requirements'])} | {b['earlier_id'] or '–'} |\n" for b in rows]
    return "".join(out)


def _ids(ids: list[str]) -> str:
    return ", ".join(i.removeprefix("HAZ-") for i in ids) or "–"


def evidence(plan: dict) -> str:
    uses = [_load("intended_use.json"), _load("intended_use_medibot.json")]
    claims, hazards = _load("claims.json")["claims"], _load("hazards.json")["hazards"]
    caps, study = _load("capabilities.json")["capabilities"], _load("phase14_validation_plan.json")
    weak, view = _load("weaknesses.json")["weaknesses"], {c["id"]: c for c in plan["capabilities"]}
    if any(x["release_eligibility"] not in ("not_eligible", "prohibited") for x in claims) or any(h["residual_risk"] != "not_evaluated" for h in hazards):
        raise SystemExit("a claim or a hazard was decided: this page says that none is, change it by hand")
    lock = {"runtime_release_gate": "Locked in production", "always_on_safety_net": "Always on", "prohibited": "Forbidden",
            "not_implemented": "Does not exist"}
    out = ["# From intended use to evidence (RG-04)\n\n", HEAD, "Two applications, two intended uses, two questions to the lawyer (SEP-5). An approval of one is none of the other.\n\n",
           *(f"**Intended use of {use['product']}** (`{use['version']}`, **not approved**): {use['intended_purpose']}\n\n" for use in uses),
           f"Kept: **{len(hazards)} hazards**, the remaining risk of none is judged; **{len(study['hazard_candidates'])} candidates**; **{len(weak)} weaknesses**. "
           "No claim may be used: 0 approved. No study has begun.\n\n",
           "| Function | Application | Claims | Hazards (HAZ-) | Studies needed | Release gates passed | Today |\n|---|---|---|---|---|---|---|\n"]
    for c in caps:
        out.append(f"| {c['name']} (`{c['id']}`) | {OWNER[c['application']]} | {', '.join(x['id'] for x in claims if x['capability'] == c['id']) or 'none recorded'} | "
                   f"{_ids([h['id'] for h in hazards if c['id'] in (h['capability'], *h.get('further_capabilities', []))])} | {', '.join(view[c['id']]['studies']) or '–'} | "
                   f"{'0 of ' + str(len(c['required_gates'])) if c['required_gates'] else '–'} | {lock[c['enforcement']]} |\n")
    out.append("\n## What each claim still needs\n\n| Claim | Text | Function | Validation needed | Evidence today |\n|---|---|---|---|---|\n")
    out += [f"| {x['id']} | {x['exact_claim']} | `{x['capability']}` | {x['required_validation']} | {x['evidence_status'].replace('_', ' ')} |\n" for x in claims]
    out.append("\n## Studies\n\n| | Name | Protocol | State |\n|---|---|---|---|\n")
    out += [f"| {k} | {v['name']} | {_link(v['protocol'])} | {v['status'].replace('_', ' ')} |\n" for k, v in study["studies"].items()]
    out.append("\n## Candidates for new hazards\n\nThe clinical safety officer decides; none is counted among the hazards.\n\n| ID | Hazard |\n|---|---|\n")
    out += [f"| {c['id']} | {c['hazard']} |\n" for c in study["hazard_candidates"]]
    out.append("\n## Weaknesses\n\n| ID | Weakness | Status |\n|---|---|---|\n")
    out += [f"| {w['id']} | {w['title']} | {w['status'].replace('_', ' ')} |\n" for w in weak]
    out.append("\n**Pilot:** the 12 conditions are in the [eligibility matrix](../../clinical/phase15/ELIGIBILITY_MATRIX.md), none is met. **Limits for passing:** "
               "[acceptance matrix](../../clinical/phase14/ACCEPTANCE_MATRIX.md), all proposed.\n")
    return "".join(out)


def pages() -> dict[Path, str]:
    plan = _load("phase16_regulatory_plan.json")
    _check(plan)
    return {OUT / "READINESS_MATRIX.md": matrix(plan), OUT / "BLOCKER_REGISTER.md": blockers(plan), OUT / "EVIDENCE_TRACEABILITY.md": evidence(plan)}


def main() -> int:
    stale = []
    for path, text in pages().items():
        text = re.sub(r"[ \t]+\n", "\n", text)
        if "--check" in sys.argv:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(path.name)
        else:
            path.write_text(text, encoding="utf-8", newline="\n")
    print("regulatory pages:", f"out of date: {', '.join(stale)}" if stale else "OK")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
