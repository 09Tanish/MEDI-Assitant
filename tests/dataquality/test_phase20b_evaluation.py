"""Phase 20B evaluation integrity: frozen sets unchanged, v1 results preserved, reported numbers reproducible."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DQ = ROOT / "evaluation" / "data_quality"
RES = json.loads((ROOT / "docs" / "evaluation" / "phase20b_results.json").read_text(encoding="utf-8"))


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_frozen_case_files_match_their_records():
    for case, frozen in (("cases_v1.json", "FROZEN.json"), ("cases_v2_regression.json", "FROZEN_v2.json"),
                         ("independent_v1/cases.json", "independent_v1/FROZEN.json")):
        assert _sha(DQ / case) == json.loads((DQ / frozen).read_text(encoding="utf-8"))["sha256"]


def test_v1_case_file_and_original_results_are_preserved():
    assert _sha(DQ / "cases_v1.json") == "d7ba42f0df748400ada115f88627f31697de911d6137c64ab19f67ce78764672"
    orig = json.loads((ROOT / "docs" / "evaluation" / "phase20_results.json").read_text(encoding="utf-8"))
    assert orig["conversion"]["correct"] == {"correct": 20, "total": 22, "rate": 0.9091}
    assert [f["id"] for f in orig["conversion"]["failures"]] == ["C06", "C11"]


def test_reported_results_match_a_fresh_run(tmp_path):
    out = tmp_path / "r.json"
    subprocess.run([sys.executable, str(ROOT / "tools" / "evaluate_phase20b.py"), "--out", str(out)], check=True,
                   cwd=ROOT, capture_output=True, env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin"})
    new = json.loads(out.read_text(encoding="utf-8"))
    for part in ("v1_rerun", "v2_regression", "fresh_set"):
        a = {k: v for k, v in new[part].items() if k != "failures"}
        b = {k: v for k, v in RES[part].items() if k != "failures"}
        assert a == b, part


def test_no_unsafe_conversion_and_v1_detection_not_regressed():
    assert RES["fresh_set"]["unsafe_conversions_performed"] == 0
    assert RES["v1_rerun"]["unsafe_conversions_performed"] == 0
    assert RES["v1_rerun"]["detection"] == {"correct": 17, "total": 17, "rate": 1.0}
    assert RES["v1_rerun"]["conversion_failures"] == ["C06", "C11"]
    assert any("NOT an author-independent" in n for n in RES["notes"])
