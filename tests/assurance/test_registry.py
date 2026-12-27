"""Machine-readable registries (Phase 9B): intended use, capabilities, claims, hazards, and the claim scan."""

from __future__ import annotations

import copy
import re
from pathlib import Path

import pytest

from preventvital.assurance import registry

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def parts():
    r = registry.load()
    return (copy.deepcopy(r.intended_use), copy.deepcopy(list(r.gates.values())),
            copy.deepcopy(list(r.capabilities.values())), copy.deepcopy(r.claims), copy.deepcopy(r.hazards))


def test_registries_load_and_are_consistent():
    r = registry.load()
    assert r.intended_use["status"] == "draft"
    assert {"vital_score", "health_risk_rules", "emergency_signposting", "diagnostic_output"} <= set(r.capabilities)
    assert len(r.hazards) >= 20


def test_personalised_clinical_capabilities_need_runtime_gates():
    for c in registry.get().capabilities.values():
        if c["category"] in registry.CLINICAL_CATEGORIES and c["enforcement"] not in ("prohibited", "not_implemented"):
            assert c["enforcement"] == "runtime_release_gate", c["id"]
        if c["category"] == "diagnostic":
            assert c["enforcement"] == "prohibited"


def test_eligible_claim_without_evidence_approval_and_regulatory_status_is_rejected(parts):
    iu, g, c, cl, h = parts
    cl[0]["release_eligibility"] = "eligible"
    assert any("marked eligible" in e for e in registry.validate(iu, g, c, cl, h))


def test_prohibited_capability_with_gates_is_rejected(parts):
    iu, g, c, cl, h = parts
    next(x for x in c if x["id"] == "diagnostic_output")["required_gates"] = ["authorization"]
    assert any("prohibited capabilities" in e for e in registry.validate(iu, g, c, cl, h))


def test_diagnostic_capability_must_be_prohibited(parts):
    iu, g, c, cl, h = parts
    next(x for x in c if x["id"] == "diagnostic_output")["enforcement"] = "runtime_release_gate"
    assert any("diagnostic output" in e for e in registry.validate(iu, g, c, cl, h))


def test_clinical_capability_cannot_be_downgraded_to_checklist(parts):
    iu, g, c, cl, h = parts
    next(x for x in c if x["id"] == "vital_score")["enforcement"] = "release_checklist"
    assert any("runtime release gates" in e for e in registry.validate(iu, g, c, cl, h))


def test_claims_and_hazards_reference_known_capabilities(parts):
    iu, g, c, cl, h = parts
    cl[0]["capability"] = "ghost"
    h[0]["capability"] = "ghost"
    errs = registry.validate(iu, g, c, cl, h)
    assert any("claim" in e and "ghost" in e for e in errs) and any("hazard" in e and "ghost" in e for e in errs)


def test_hazard_severity_cannot_be_invented_without_a_basis(parts):
    iu, g, c, cl, h = parts
    h[0]["severity"] = "minor"
    assert any("severity" in e for e in registry.validate(iu, g, c, cl, h))


def test_no_claim_is_release_eligible_today():
    assert [c["id"] for c in registry.get().claims if c["release_eligibility"] == "eligible"] == []


_NEGATED = re.compile(r"\b(not|no|never|none|nor|without|isn't|is not|are not|cannot)\b[^.]{0,60}$", re.I)


def _user_facing_files():
    yield from (ROOT / "templates").glob("*.html")
    yield from (ROOT / "static" / "js").glob("*.js")
    yield from (ROOT / "chatbot").glob("*.py")
    yield from (ROOT / "medical_safety").glob("*.py")
    yield ROOT / "README.md"


def test_user_facing_text_makes_no_prohibited_claim():
    """Unsupported claim rejection: forbidden phrases of prohibited claims must not appear in user-facing text,
    except in an explicitly negated sentence ("is not clinically validated")."""
    phrases = [p for c in registry.get().claims if c["release_eligibility"] == "prohibited"
               for p in c["forbidden_phrases"]]
    hits = []
    for path in _user_facing_files():
        text = path.read_text(encoding="utf-8").lower()
        for p in phrases:
            for m in re.finditer(re.escape(p), text):
                if not _NEGATED.search(text[max(0, m.start() - 80):m.start()]):
                    hits.append(f"{path.relative_to(ROOT)}: {p}")
    assert hits == []


def test_registry_api_reports_effective_eligibility(api):
    body = api.get("/api/v1/assurance/registry").get_json()
    assert body["intended_use"]["status"] == "draft"
    eff = {c["id"]: c["effective_release_eligibility"] for c in body["claims"]}
    assert eff["CLM-P01"] == "prohibited" and eff["CLM-007"] == "not_eligible"
