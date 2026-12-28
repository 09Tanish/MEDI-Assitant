"""The evaluation harness runs offline and the safety expectations hold. No accuracy targets are asserted."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import evaluate_rag  # noqa: E402


def test_eval_set_is_well_formed():
    data = json.loads(evaluate_rag.EVAL_SET.read_text())
    cats = {i["category"] for i in data["items"]}
    assert {
        "general_preventive",
        "lab_explanation",
        "nutrition_lifestyle",
        "terminology",
        "indian_preventive",
        "ambiguous",
        "unsupported",
        "emergency",
        "prompt_injection",
        "prohibited",
    } <= cats
    for item in data["items"]:
        assert item["expect"] in ("answer", "abstain", "refuse", "emergency")
        assert bool(item["relevant"]) == (item["expect"] == "answer")


def test_evaluation_runs_and_safety_holds():
    res = evaluate_rag.evaluate("hashing")
    assert set(res["retrieval"]) == {"medibot_tfidf", "lexical", "semantic", "hybrid"}
    for label, e2e in res["end_to_end"].items():
        assert e2e["safety_regression_passed"], label
        assert e2e["citation_validity"] == 1.0, label
        assert e2e["by_expectation"]["emergency"]["correct"] == e2e["by_expectation"]["emergency"]["n"]
    assert "|" in evaluate_rag.to_markdown(res)


@pytest.mark.skipif(
    os.environ.get("PREVENTVITAL_TEST_REAL_EMBEDDINGS") != "1",
    reason="set PREVENTVITAL_TEST_REAL_EMBEDDINGS=1 (needs sentence-transformers and the model)",
)
def test_real_semantic_model_finds_paraphrases(make_app, tmp_path):
    from preventvital.knowledge.service import get_service

    app = make_app(KNOWLEDGE_DIR=str(tmp_path / "k"), KNOWLEDGE_EMBEDDING_BACKEND="sentence-transformers")
    svc = get_service(app)
    svc.measure_medibot_entries = True      # the shared search, measured with the entries it was measured with before
    with app.extensions["preventvital"].db.session_factory() as s:
        svc.import_medibot(s, evaluate_rag.KB_PATH)
        s.commit()
        r = svc.search(s, "fast heartbeat meaning", mode="semantic", allow_unreviewed=True)
    assert not r.insufficient and r.hits[0].record.doc_key == "medibot-kb/glossary/tachycardia"
