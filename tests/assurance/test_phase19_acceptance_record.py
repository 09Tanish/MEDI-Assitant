"""Owner's acceptance of Phase 19 (2026-12-23): engineering progression only, and Phases 22, 24 and 25 only."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_acceptance_is_conditional_and_bounded():
    r = json.loads((ROOT / "governance/phase19_acceptance_2026-12-23.json").read_text())
    assert r["independent_clinical_approval"] is False and r["phase_complete"] is False and r["unmet"]
    assert r["next_phases"] == ["22", "24", "25"] and r["stop_after"] == "25"
    assert (ROOT / r["gate"]).exists()


def test_no_clinical_model_was_approved():
    reg = json.loads((ROOT / "governance/clinical_model_registry.json").read_text())
    assert all(m["approval"]["status"] == "not_approved" for m in reg["models"])
