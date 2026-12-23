"""Phase 25: the final integration record claims only what was shown."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def test_record_claims_no_validation_or_clinical_readiness():
    r = _json("docs/evaluation/phase25_release.json")
    assert r["synthetic_data_only"] is True
    assert r["status"] == {"engineering_delivered": True, "integration_ready_technically": True, "merged": False,
                           "independently_validated": False, "clinically_ready": False, "deployed": False}
    assert r["document_reading"]["independent_result"] is False
    assert r["journey"]["failed"] == 0 and r["journey"]["passed"] == r["journey"]["checks"]


def test_migrations_are_one_chain_with_downgrades():
    down = {}
    for f in (ROOT / "migrations" / "versions").glob("*.py"):
        text = f.read_text(encoding="utf-8")
        rev = re.search(r'^revision.*?= "(\w+)"', text, re.M).group(1)
        down[rev] = re.search(r"^down_revision.*?= (.+)$", text, re.M).group(1).strip().strip('"')
        assert "def downgrade" in text, f.name
    parents = [p for p in down.values() if p != "None"]
    assert len(parents) == len(set(parents)) == len(down) - 1 and set(parents) <= set(down)


def test_no_weakness_or_hazard_is_closed_without_evidence():
    for w in _json("governance/weaknesses.json")["weaknesses"]:
        assert w["status"] != "closed" or w.get("closure_evidence"), w["id"]
    assert {h["status"] for h in _json("governance/hazards.json")["hazards"]} == {"open"}
