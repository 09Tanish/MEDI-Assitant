"""Owner's combined decision (2026-12-22) on Phase 18C, 20B and 21B: conditional engineering acceptance only.

Keeps the decision from eroding: no package is recorded as complete, every unmet target and open weakness stays listed,
and the release restrictions the record relies on stay in force.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REC = json.loads((ROOT / "governance" / "remediation_acceptance_2026-12-22.json").read_text())
WEAK = {w["id"]: w for w in json.loads((ROOT / "governance" / "weaknesses.json").read_text())["weaknesses"]}


def test_no_remediation_package_is_recorded_as_complete():
    assert REC["decision"] == "conditional_engineering_acceptance"
    assert [p["phase"] for p in REC["packages"]] == ["18C", "20B", "21B"]
    assert all(p["phase_complete"] is False for p in REC["packages"])
    assert "No phase is accepted as complete" in REC["statement"]
    assert json.loads((ROOT / "governance/phase18_acceptance.json").read_text())["phase18_complete"] is False


def test_pr22_verification_rests_on_successful_ci_for_the_accepted_commit():
    v = REC["pr22_verification"]
    assert v["head"].startswith("9a2350d")
    assert len(v["ci_runs"]) == 2
    for run in v["ci_runs"]:
        assert set(run["jobs"]) == {"test", "ncd-eval", "rag-eval", "frontend", "security", "container"}
        assert set(run["jobs"].values()) == {"success"}


def test_every_kept_open_weakness_is_still_unclosed():
    assert set(REC["kept_open"]) == set(WEAK)
    for wid in REC["kept_open"]:
        assert WEAK[wid]["status"] != "closed", wid


def test_unmet_ocr_targets_and_named_residuals_are_recorded():
    text = json.dumps(REC["unmet_requirements_and_targets"])
    for needle in ("0.98", "0.90", "trimester", "W26", "W27", "W28", "W21", "W23", "real-report".lower()):
        assert needle.lower() in text.lower(), needle
    assert WEAK["W27"]["status"] == "open" and WEAK["W28"]["status"] == "open"


def test_safety_assessment_basis_still_holds_unparsed_interval_is_not_stored_as_numbers():
    from preventvital.labs import normalize
    src = Path(normalize.__file__).read_text()
    assert "rng = None" in src and 'warnings.append("invalid_reference_range")' in src
    assert REC["critical_safety_assessment"]["result"] == "no critical safety defect identified"
