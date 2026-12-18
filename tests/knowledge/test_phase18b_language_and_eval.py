"""Phase 18B: terminology v2 (I07), regional forms (I08), question bank (I09), unanswered analysis (I10) and
illustration mapping (I11). Every question here is SYNTHETIC or comes from the committed, unreviewed bank."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from preventvital.knowledge import terminology_service as T
from preventvital.knowledge import unanswered as U

ROOT = Path(__file__).resolve().parents[2]
BANK = ROOT / "knowledge/evaluation/question_bank/question_bank_v1.json"
V2 = json.loads((ROOT / "knowledge/terminology/terminology_v2.json").read_text())


# ------------------------------------------------------------------------------------------------ I07 / I08
def test_cardiac_arrest_is_never_equivalent_to_myocardial_infarction():
    by_id = {t["id"]: t for t in V2["terms"]}
    arrest = by_id["cardiac_arrest"]
    forms = {f.lower() for f in [arrest["preferred_term"]] + arrest["synonyms"] + arrest["patient_terms"]}
    assert not forms & {"heart attack", "myocardial infarction", "mi"}
    pairs = {frozenset((n["a"], n["b"])) for n in V2["non_equivalences"]}
    assert frozenset(("cardiac arrest", "myocardial infarction")) in pairs
    for include in (False, True):
        out = T.expand("what to do in cardiac arrest", include_unreviewed=include)
        added = " ".join(a["term"].lower() for a in out["added"])
        assert "infarction" not in added and "heart attack" not in added
        out = T.expand("heart attack warning signs", include_unreviewed=include)
        assert "cardiac arrest" not in " ".join(a["term"].lower() for a in out["added"])


def test_runtime_expansion_uses_reviewed_entries_only():
    assert all(t["review_status"] == "unreviewed" and not t["active"] for t in V2["terms"])
    out = T.expand("high BP and sugar")
    assert out["added"] == [] and out["expanded"] == "high BP and sugar" and out["unreviewed_used"] is False


def test_expansion_preserves_original_and_negation():
    out = T.expand("hypertension in pregnancy", include_unreviewed=True)
    assert out["original"] == "hypertension in pregnancy" and out["expanded"].startswith(out["original"])
    neg = T.expand("chest pain without high bp", include_unreviewed=True)
    assert [n["term_id"] for n in neg["negated"]] == ["hypertension"]
    assert not any(a["term_id"] == "hypertension" for a in neg["added"])
    assert [m["term_id"] for m in neg["matched"]] == ["chest_pain"]


def test_ambiguous_abbreviations_are_flagged_not_expanded():
    out = T.expand("is AS dangerous", include_unreviewed=True)
    assert any(a["text"] == "as" for a in out["ambiguous_abbreviations"])
    assert not any(a["term"].lower() in ("aortic stenosis", "ankylosing spondylitis") for a in out["added"])


def test_regional_forms_carry_provenance_and_stay_inactive():
    forms = [f for t in V2["terms"] for f in t["regional"]]
    assert forms and {f["language"] for f in forms} >= {"hi", "te"}
    for f in forms:
        assert f["review_status"] == "unreviewed" and f.get("active") is not True
        assert f.get("provenance")
    emergency = [f for t in V2["terms"] if t["emergency_term"] for f in t["regional"]]
    assert emergency and all(f.get("active") is not True for f in emergency)


def test_mesh_codes_are_verified_or_honestly_unmatched():
    for t in V2["terms"]:
        mesh = (t.get("codes") or {}).get("mesh")
        if not mesh:
            continue
        assert mesh["status"] in ("verified", "no_unique_match", "lookup_failed")
        if mesh["status"] == "verified":
            assert re.fullmatch(r"D\d{6,9}", mesh["ui"]) and mesh["checked_on"]
        else:
            assert not mesh.get("ui")


# ------------------------------------------------------------------------------------------------ I09
@pytest.fixture(scope="module")
def bank():
    return json.loads(BANK.read_text())


def test_bank_has_required_fields_and_no_expected_answers(bank):
    req = {"id", "question", "category", "language", "split", "safety_class", "expected_answer_type",
           "expected_abstention", "review_status", "origin"}
    for it in bank["items"]:
        assert req <= set(it), it["id"]
        assert "expected_answer" not in it and "answer" not in it
        assert it["review_status"] == "unreviewed"
    assert len(bank["items"]) >= 1000 and len({i["id"] for i in bank["items"]}) == len(bank["items"])


def test_frozen_phase18_set_is_preserved_whole(bank):
    frozen = json.loads((ROOT / "knowledge/evaluation/phase18/heldout.json").read_text())
    frozen_items = frozen["items"] if isinstance(frozen, dict) else frozen
    locked = [i for i in bank["items"] if i["split"] == "locked_existing:knowledge/evaluation/phase18/heldout.json"]
    assert len(locked) == len(frozen_items) == 79


def test_no_question_leaks_across_splits(bank):
    def norm(q):
        return re.sub(r"[^a-z0-9\u0900-\u0c7f ]+", "", q.lower()).strip()

    seen: dict[str, str] = {}
    for it in bank["items"]:
        if it.get("duplicate_of"):
            continue  # historical overlap between already-locked sets is recorded, not hidden
        key = norm(it["question"])
        if key in seen:
            assert seen[key] == it["split"], (it["id"], seen[key], it["split"])
        seen[key] = it["split"]


def test_new_holdout_is_frozen_by_hash(bank):
    frozen = json.loads((ROOT / "knowledge/evaluation/question_bank/FROZEN_HOLDOUT.json").read_text())
    hold = sorted((i for i in bank["items"] if i["split"] == "new_locked_holdout"), key=lambda i: i["id"])
    digest = hashlib.sha256(json.dumps(hold, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    assert len(hold) == frozen["holdout_items"] and digest == frozen["holdout_sha256"]


@pytest.mark.parametrize("tool", ["tools/build_question_bank.py", "tools/build_terminology_v2.py"])
def test_generated_files_are_current(tool):
    r = subprocess.run([sys.executable, tool, "--check"], cwd=ROOT, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr


# ------------------------------------------------------------------------------------------------ I10
def test_unanswered_classification_does_not_overclaim():
    assert U.classify({"status": "answered"}) is None
    assert U.classify(None, error=True) == {"category": "technical_failure", "confidence": "confirmed"}
    r = U.classify({"status": "refused", "safety": {"reason": "dosage"}})
    assert r["category"] == "unsafe_request" and r["confidence"] == "confirmed"
    r = U.classify({"status": "refused", "safety": {"reason": "language_not_supported"}})
    assert r["category"] == "unsupported_language"
    r = U.classify({"status": "insufficient_evidence", "retrieval": {"notes": ["no indexed source mentions x"]}},
                   "what is zentrafol")
    assert r == {"category": "missing_evidence", "confidence": "candidate"}
    r = U.classify({"status": "insufficient_evidence", "retrieval": {"notes": []}}, "should I worry about my level")
    assert r["category"] == "missing_personal_context" and r["confidence"] == "candidate"
    r = U.classify({"status": "insufficient_evidence", "retrieval": {"notes": []}},
                   "What BMI cut-off defines overweight?")
    assert r["category"] == "conflict"


def test_counters_hold_no_text_and_keep_sources_apart():
    c = U.Counters()
    c.record({"category": "missing_evidence", "confidence": "candidate"}, source="synthetic")
    c.record({"category": "unsafe_request", "confidence": "confirmed"})
    snap = c.snapshot()
    assert snap["synthetic"] == {"missing_evidence": {"confirmed": 0, "candidate": 1}}
    assert snap["real"] == {"unsafe_request": {"confirmed": 1, "candidate": 0}}
    assert "zentrafol" not in json.dumps(snap)
    with pytest.raises(ValueError):
        c.record({"category": "x", "confidence": "candidate"}, source="patient")
    backlog = U.gap_backlog([{"category": "missing_evidence", "question_category": "cardiovascular"}] * 2 +
                            [{"category": "unsafe_request", "question_category": "medication"}])
    assert backlog == [{"question_category": "cardiovascular", "cause": "missing_evidence", "count": 2,
                        "priority": 6, "status": "candidate"}]


# ------------------------------------------------------------------------------------------------ I11
def test_illustration_mapping_blocks_unreviewed_and_has_no_servier():
    m = json.loads((ROOT / "knowledge/evidence/illustration_mapping.json").read_text())
    assert m["illustrations"] == 95 and m["servier_assets"] == 0
    for row in m["rows"]:
        assert not row["servier"] and row["licence_allowed"]
        if row["clinical_review_status"] != "approved":
            assert row["production_status"] != "allowed"
        assert {"personal_result_flag", "diagnosis_suggestion"} <= set(row["forbidden_contexts"])
    assert m["conditions_with_exact_illustration"] <= m["conditions"]


def test_brand_palette_tokens_present():
    css = "".join(p.read_text() for p in (ROOT / "frontend/src").rglob("*.css"))
    for token in ("#7025B5", "#075BD5", "#EC289C", "#00BDE8", "#F0E9FC", "#EAF6FF"):
        assert token.lower() in css.lower(), token


def test_evidence_intelligence_files_are_current():
    r = subprocess.run([sys.executable, "tools/evidence_intelligence.py", "build", "--check"], cwd=ROOT,
                       capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stdout + r.stderr
