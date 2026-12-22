"""Owner's overnight decision (2026-12-22): conditional engineering progression through Phases 19, 22, 24 and 25 only."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REC = json.loads((ROOT / "governance/overnight_engineering_authorization_2026-12-22.json").read_text())


def test_it_is_not_clinical_approval_and_covers_four_phases_only():
    assert REC["independent_clinical_approval"] is False
    assert REC["phase_order"] == ["19", "22", "24", "25"] and REC["stop_after"] == "25"
    assert REC["phase23"]["phase_complete"] is False
    assert any("main" in x for x in REC["not_authorized"]) and any("Weakening tests" in x for x in REC["not_authorized"])


def test_no_weakness_was_closed_by_the_authorization():
    weak = {w["id"]: w for w in json.loads((ROOT / "governance/weaknesses.json").read_text())["weaknesses"]}
    assert len(REC["kept_open"]) == 28
    for wid in REC["kept_open"]:
        assert weak[wid]["status"] != "closed", wid


def test_no_clinical_model_was_activated():
    reg = json.loads((ROOT / "governance/clinical_model_registry.json").read_text())
    assert reg["models"] and all(m["approval"] == {"status": "not_approved", "record": None} for m in reg["models"])
