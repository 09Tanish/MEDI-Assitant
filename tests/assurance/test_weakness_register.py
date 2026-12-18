"""Weakness remediation register (Master Roadmap V3.1)."""

import copy
import json
from pathlib import Path

from tools import check_traceability

ROOT = Path(__file__).resolve().parents[2]
REGISTER = json.loads((ROOT / "governance" / "weaknesses.json").read_text(encoding="utf-8"))
ROADMAP = (ROOT / "docs" / "architecture" / "MASTER_PROJECT_ROADMAP.md").read_text(encoding="utf-8")


def _by_id():
    return {w["id"]: w for w in REGISTER["weaknesses"]}


def test_register_has_all_twelve_weaknesses_with_every_field():
    """The twelve V3.1 weaknesses stay registered; later phases append (Phase 21 added W13-W23) without gaps."""
    ws = _by_id()
    assert {f"W{n:02d}" for n in range(1, 13)} <= set(ws)
    assert sorted(ws) == [f"W{n:02d}" for n in range(1, len(ws) + 1)]
    assert len(ws) >= 23
    assert check_traceability.weakness_problems() == []
    for w in ws.values():
        for f in check_traceability.WEAKNESS_FIELDS:
            assert w[f] not in (None, "") or f in ("dependencies", "closure_evidence")


def test_assignments_follow_the_v31_instruction():
    def phases(wid):
        return {a.get("phase") or a.get("gate") for a in _by_id()[wid]["assigned"]}
    assert phases("W01") == {"19", "23"}
    assert phases("W02") == {"19"}
    assert phases("W03") == {"23", "14"}
    assert phases("W04") == {"19"}
    assert phases("W05") == {"19", "22"}
    assert phases("W06") == {"24", "25"}
    assert phases("W07") == {"20"}
    assert phases("W08") == {"24"}
    assert phases("W09") == {"22", "14"}
    assert phases("W10") == {"14"}
    assert phases("W11") == {"before Phase 20"}
    assert phases("W12") == {"before Phase 20", "25"}


def test_nothing_is_closed_and_no_closure_evidence_is_invented():
    for w in REGISTER["weaknesses"]:
        assert w["status"] != "closed"
        if w["status"] != "remediated_pending_verification":
            assert w["closure_evidence"] == []
        for e in w["closure_evidence"]:
            assert e["verified_by"] is None  # nobody has verified closure yet; never invented
    assert _by_id()["W12"]["status"] == "in_progress"  # plan authorized; merges and Phase 25 outstanding
    assert _by_id()["W11"]["status"] == "remediated_pending_verification"  # decision recorded, owner confirmation pending
    assert "ac7b82e29e3843bc0977bb8a731a07b2fd61ba9f" in (ROOT / "docs/quality/R1_BASELINE_DECISION.md").read_text()


def test_closing_needs_evidence_not_phase_completion():
    doc = copy.deepcopy(REGISTER)
    doc["weaknesses"][0]["status"] = "closed"
    assert any("without closure evidence" in p for p in check_traceability.weakness_problems(doc))
    doc["weaknesses"][0]["closure_evidence"] = [{"path": "docs/does-not-exist.md"}]
    probs = check_traceability.weakness_problems(doc)
    assert any("closure evidence missing" in p for p in probs)
    assert any("named verifier" in p for p in probs)


def test_no_new_numbered_phases_can_be_assigned():
    doc = copy.deepcopy(REGISTER)
    doc["weaknesses"][1]["assigned"] = [{"phase": "26", "scope": "x"}]
    assert any("unknown phase" in p for p in check_traceability.weakness_problems(doc))


def test_phase20_is_gated_on_baseline_decision():
    assert "V3.1" in ROADMAP
    assert ("Phase 20 → Phase 21 → Phase 23 → Phase 19 → Phase 22 → Phase 24 → Phase 25 → Phase 14 → Phase 15 → "
            "Phase 16 → Phase 17") in ROADMAP
    assert "W11" in ROADMAP and "before Phase 20" in ROADMAP
    assert "28" in ROADMAP
