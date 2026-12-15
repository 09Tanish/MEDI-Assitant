"""The evaluation script runs on the committed synthetic samples and reports well-formed metrics."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import evaluate_lab_extraction as ev  # noqa: E402
import lab_samples  # noqa: E402

from .conftest import needs_ocr  # noqa: E402


def test_committed_samples_match_generator():
    labels = json.loads((ROOT / "samples" / "lab_reports" / "labels.json").read_text(encoding="utf-8"))
    assert "Synthetic" in labels["note"]
    assert {Path(f).stem for f in labels["files"]} == set(lab_samples.SAMPLES)
    for fname in labels["files"]:
        assert (ROOT / "samples" / "lab_reports" / fname).exists()


@needs_ocr
def test_evaluation_metrics_are_well_formed():
    report = ev.evaluate(ROOT / "samples" / "lab_reports")
    assert report["synthetic_only"] is True and "Not an estimate of real-world accuracy" in report["caveat"]
    assert report["files"] == len(lab_samples.SAMPLES)
    for field, m in report["fields"].items():
        assert field in ev.FIELDS
        for key in ("precision", "recall"):
            assert m[key] is None or 0.0 <= m[key] <= 1.0
        assert m["correct"] <= min(m["extracted"], m["expected"])
    assert 0.0 <= report["file_exact_match"] <= 1.0
