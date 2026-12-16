"""Dataset registry (Phase 9B): nothing restricted downloaded, no patient-level data in the repository or RAG index."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_dataset_registry_policy():
    reg = json.loads((ROOT / "governance" / "datasets.json").read_text())
    ids = {d["id"] for d in reg["datasets"]}
    assert {"icmr_indiab", "nfhs", "lasi", "who_steps", "who_gho", "gbd", "nhanes", "framingham", "mimic_iv",
            "physionet", "ptb_xl", "mit_bih", "uk_biobank"} <= ids
    for d in reg["datasets"]:
        assert d["downloaded"] is False and d["patient_level_data_in_repo"] is False, d["id"]
        assert d["reference_status"] and d["access_terms_status"], d["id"]
        if d.get("reference") and d["reference"].get("pmid"):
            assert d["reference_status"].startswith("verified"), d["id"]


def test_rag_corpus_contains_no_research_dataset_records():
    corpus = ROOT / "knowledge" / "corpus"
    names = " ".join(p.name.lower() for p in corpus.rglob("*")) if corpus.exists() else ""
    for forbidden in ("mimic", "ukb_", "nhanes_", "ptbxl"):
        assert forbidden not in names
