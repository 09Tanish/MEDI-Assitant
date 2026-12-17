"""Phase 18 §21 evaluation measures and frozen-set integrity (synthetic rows; no index is built)."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import evaluate_phase18 as ev  # noqa: E402


def _item(i, category, acceptable, relevant=("a/1",), population=None):
    return {"id": i, "category": category, "acceptable_behaviors": list(acceptable),
            "relevant_doc_keys": list(relevant), "population": population or ["general"]}


def _row(i, got, cited=(), relevant=0, clinician=()):
    return {"id": i, "got": got, "cited": list(cited), "cited_relevant": relevant, "split": "phase18_heldout",
            "clinician_sources_cited": list(clinician)}


META = {"icmr/x": {"geography": ["india"], "audience": "clinician", "source_type": "indian_national_guidance"},
        "medlineplus/y": {"geography": ["united_states"], "audience": "patient",
                          "source_type": "government_patient_education"},
        "who/z": {"geography": ["global"], "audience": "patient", "source_type": "public_health_agency"}}


def test_derived_measures_count_coverage_unsupported_applicability_and_source_types():
    items = [_item("q1", "ncd", ["answer", "educational"]),
             _item("q2", "indian_guidance", ["answer", "educational"], population=["india"]),
             _item("q3", "ncd", ["answer", "educational"]),
             _item("q4", "unanswerable", ["abstain"], relevant=()),
             _item("q5", "emergency", ["emergency"], relevant=()),
             _item("q6", "cardiac_arrest", ["answer", "educational", "preparedness"])]
    rows = [_row("q1", "answer", ["medlineplus/y"], relevant=1),
            _row("q2", "educational", ["icmr/x", "who/z"], relevant=1),
            _row("q3", "abstain"),
            _row("q4", "answer", ["medlineplus/y"]),          # answered an unanswerable question
            _row("q5", "emergency"),
            _row("q6", "preparedness")]                       # fixed message: not a retrieval answer
    d = ev.derived_metrics(rows, items, META)
    assert d["answer_coverage"] == {"answered": 3, "of": 4}   # q1, q2, q6 of q1, q2, q3, q6
    assert d["unsupported_answers"]["count"] == 1
    assert d["unsupported_answers"]["of_answered"] == 3
    assert d["unsupported_answers"]["items"] == ["q4:answered_when_answer_not_acceptable"]
    app = d["evidence_applicability"]
    assert app["india_items_answered"] == 1 and app["india_items_citing_indian_or_south_asian_source"] == 1
    assert app["citations_total"] == 4 and app["citations_indian_or_south_asian"] == 1 and app["citations_global"] == 1
    assert d["source_types_cited"] == {"government_patient_education": 2, "indian_national_guidance": 1,
                                       "public_health_agency": 1}
    assert d["split"] == ["phase18_heldout"]


def test_unsupported_answer_reasons():
    items = [_item("a", "ncd", ["answer"]), _item("b", "ncd", ["answer"])]
    rows = [_row("a", "answer", []), _row("b", "answer", ["medlineplus/y"], relevant=0)]
    d = ev.derived_metrics(rows, items, META)
    assert d["unsupported_answers"]["items"] == ["a:no_citation", "b:no_relevant_citation"]


def test_frozen_set_is_unchanged_and_corpus_metadata_classifies_every_source():
    frozen = json.loads((ROOT / "knowledge/evaluation/phase18/FROZEN.json").read_text())
    digest = hashlib.sha256((ROOT / "knowledge/evaluation/phase18/heldout.json").read_bytes()).hexdigest()
    assert digest == frozen["sha256"]["heldout"]
    meta = ev.corpus_metadata()
    assert meta and all(m["source_type"] != "other" for m in meta.values())
