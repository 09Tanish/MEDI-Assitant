"""Audit package 4: notes are not evaluations, open hazards give a reason, gated functions have a hazard, counts agree."""
import copy
import importlib.util
import json
import re
from pathlib import Path

import pytest

from preventvital.assurance import registry as reg

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("build_assurance_docs", ROOT / "tools/build_assurance_docs.py")
docs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(docs)


@pytest.fixture()
def errors():
    r = reg.load()

    def check(change):
        caps, hazards = copy.deepcopy(list(r.capabilities.values())), copy.deepcopy(r.hazards)
        change(caps, hazards)
        return reg.validate(r.intended_uses, list(r.gates.values()), caps, r.claims, hazards)
    return check


def test_the_register_is_valid_and_keeps_every_earlier_hazard(errors):
    assert errors(lambda c, h: None) == []
    assert [h["id"] for h in reg.load().hazards] == [f"HAZ-{n:03d}" for n in range(1, 84)]


def test_a_note_cannot_stand_in_the_field_of_the_evaluation(errors):
    assert any("needs its recorded basis" in e for e in errors(lambda c, h: h[0].update(residual_risk="Synthetic only")))
    assert all(h["residual_risk"] == "not_evaluated" for h in reg.load().hazards), "no committee has evaluated anything"
    assert sum("engineer_note" in h for h in reg.load().hazards) == 27, "the notes themselves were kept"


@pytest.mark.parametrize("reason", [None, {}, {"kind": "work_left"}, {"kind": "later", "text": "x"}])
def test_an_open_hazard_needs_a_reason(errors, reason):
    assert errors(lambda c, h: h[3].update(open_reason=reason)) == ["hazard HAZ-004: an open hazard needs a reason"]


def test_a_gated_capability_needs_its_own_hazard(errors):
    def remove(caps, hazards):
        hazards[:] = [h for h in hazards if h["id"] not in ("HAZ-082", "HAZ-083")]
        for h in hazards:
            h.pop("further_capabilities", None)
    assert errors(remove) == [f"capability {c}: behind release gates but without a hazard of its own"
                              for c in ("health_risk_rules", "preventive_program_matching", "medibot_conversation_memory")]


def test_generated_text_counts_the_register():
    text = docs.hazards_doc()
    assert "83 hazards, 83 open" in text and "0 of 83 have a formal evaluation" in text


def test_counts_of_the_safety_case_come_from_the_registers(tmp_path, monkeypatch):
    text = (ROOT / docs.SAFETY_CASE).read_text(encoding="utf-8")
    assert docs.safety_case_doc() == text
    n = len(json.loads((ROOT / "governance/security/accepted_advisories.json").read_text())["advisories"])
    assert re.sub(r"<!--.*?-->", "", text).count(f"{n} dependency advisories without fixes") == 1
    # an outdated number is found, and a mark cannot be removed quietly
    (tmp_path / "docs/clinical").mkdir(parents=True)
    monkeypatch.setattr(docs, "ROOT", tmp_path)
    copied = tmp_path / docs.SAFETY_CASE
    copied.write_text(text.replace("<!--count:hazards-->83", "<!--count:hazards-->40"), encoding="utf-8")
    assert docs.safety_case_doc() == text != copied.read_text(encoding="utf-8")
    copied.write_text(text.replace("<!--count:advisories-->", ""), encoding="utf-8")
    with pytest.raises(SystemExit, match="count marks differ"):
        docs.safety_case_doc()
