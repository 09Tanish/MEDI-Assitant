"""The papers for a possible pilot say the same as the registers, and claim nothing that did not happen."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAPERS = ROOT / "docs" / "clinical" / "phase15"


def _load(name):
    return json.loads((ROOT / "governance" / name).read_text(encoding="utf-8"))


PLAN = _load("phase15_pilot_plan.json")
MATRIX = (PAPERS / "ELIGIBILITY_MATRIX.md").read_text(encoding="utf-8")


def test_no_prerequisite_is_met_without_evidence():
    assert [p["n"] for p in PLAN["prerequisites"]] == list(range(1, 13))
    for p in PLAN["prerequisites"]:
        assert not p["met"] or p["evidence"], p
    rows = [r for r in MATRIX.split("## 5.")[1].splitlines() if re.match(r"\| \d+ \|", r)]
    met = {int(r.split("|")[1]): r.rstrip("| ").split("|")[-1].strip() for r in rows}
    assert met == {p["n"]: "Yes" if p["met"] else "No" for p in PLAN["prerequisites"]}


def test_matrix_agrees_with_the_capability_register():
    caps = {c["id"]: c for c in _load("capabilities.json")["capabilities"]}
    rows = {r.split("|")[1].strip(): r.split("|") for r in MATRIX.split("## 2.")[0].splitlines() if r.startswith("| ")}
    assert len(PLAN["pilot_capabilities"]) == 9
    for f in PLAN["pilot_capabilities"]:
        row = rows[f["name"]]
        assert re.findall(r"`(\w+)`", row[2]) == f["capabilities"]
        unlocked = [c for c in f["capabilities"] if caps[c]["enforcement"] == "release_checklist"]
        assert ("RB-3" in row[3]) == bool(unlocked), f["name"]
        gates = [int(n) for n in re.findall(r"0 of (\d+)", row[4])]
        assert set(gates) == {len(caps[c]["required_gates"]) for c in f["capabilities"]}, f["name"]
        assert row[5].split(",")[0].strip() == f["highest_stage_proposed"]
        assert not f["eligible_now"] and row[6].strip() == "No"
        assert not any(caps[c]["enforcement"] == "prohibited" for c in f["capabilities"])


def test_blockers_stages_and_candidates_stay_open():
    assert {b["finding"] for b in PLAN["release_blockers"]} == {"AUD-00-008", "KL-161", "KL-164"}
    # The developer corrects; only the officer closes. RB-1 has not even been corrected.
    corrected = "corrected_in_code_awaiting_independent_check"
    assert {b["id"]: b["status"] for b in PLAN["release_blockers"]} == {"RB-1": "open", "RB-2": corrected, "RB-3": corrected}
    assert not any(b["can_be_waived"] for b in PLAN["release_blockers"])
    assert all(s["status"] == "not_started" for s in PLAN["stages"])
    report = (ROOT / "docs/quality/PHASE15_CLINICAL_PILOT_READINESS.md").read_text(encoding="utf-8")
    for g in PLAN["software_gaps"]:
        assert g["status"] == ("open" if g["id"] in ("SG-9", "SG-11") else corrected) and (g["id"] in report or g["id"] in ("SG-2", "SG-3"))
    for c in _load("phase14_validation_plan.json")["hazard_candidates"]:
        assert c["id"] in report and c["status"] == "candidate_for_clinical_safety_officer"


def test_consent_is_never_preselected_and_names_the_emergency_numbers():
    text = (PAPERS / "CONSENT_TEMPLATES.md").read_text(encoding="utf-8")
    assert "☐" in text and not re.search(r"[☑☒✓✔]|\[x\]", text, re.I)
    for part in text.split("\n## ")[1:]:
        if part[:2] in ("A.", "C.", "E.", "G."):
            assert "112" in part, part[:40]
    assert text.count("14416") >= 2
