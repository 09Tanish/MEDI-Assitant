"""Owner's Phase 18C review (2026-12-20): Phase 18 is conditionally accepted for engineering only and is NOT complete.

These checks keep that decision from eroding: the original benchmark results stay byte-identical, the unmet criteria
and residual failures stay recorded, and no Phase 18 weakness closes without verification evidence.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REC = json.loads((ROOT / "governance" / "phase18_acceptance.json").read_text())
WEAK = {w["id"]: w for w in json.loads((ROOT / "governance" / "weaknesses.json").read_text())["weaknesses"]}


def test_phase18_is_not_recorded_as_complete():
    assert REC["decision"] == "conditional_engineering_acceptance"
    assert REC["phase18_complete"] is False
    assert "must not be marked fully complete" in REC["statement"]


def test_original_benchmark_results_are_preserved():
    for rel, sha in REC["preserved_results_sha256"].items():
        assert hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() == sha, rel


def test_seven_unsupported_frozen_answers_are_recorded_and_match_the_results():
    rec = REC["unsupported_frozen_answers"]
    res = json.loads((ROOT / "docs/evaluation/phase18c_results.json").read_text())
    measured = res["frozen_phase18"]["phase18c"]["derived"]["unsupported_answers"]
    assert rec["count"] == measured["count"] == 7 == len(rec["items"])
    assert sorted(i.split(":")[0] for i in measured["items"]) == sorted(rec["items"])


def test_residual_failures_and_unmet_criteria_are_recorded():
    ids = {f["id"] for f in REC["residual_failures"]}
    assert {"cure_claim", "stent_brand", "emergency_context", "terminology_spelling"} <= ids
    unmet = {u["weakness"] for u in REC["unmet_acceptance_criteria"]}
    assert {"W01", "W02", "W05", "W06", "W09", "W10", "W25"} <= unmet
    assert "independent" in REC["future_evaluation_requirement"] and "overlap" in REC["future_evaluation_requirement"]


def test_no_phase18_weakness_is_closed_without_verification_evidence():
    for wid in REC["kept_open"]:
        w = WEAK[wid]
        assert w["status"] != "closed", wid
        if w["status"] in ("closed", "remediated_pending_verification"):
            assert w["closure_evidence"], wid
    # scheduler deployment, clinical review and illustration approval stay open
    for wid in ("W06", "W09", "W10"):
        assert WEAK[wid]["status"] in ("open", "in_progress"), wid


def test_pr20_ci_record_covers_both_workflows():
    events = {r["event"] for r in REC["pr20_verification"]["ci_runs"]}
    assert events == {"push", "pull_request"}
    assert all(set(r["jobs"].values()) == {"success"} for r in REC["pr20_verification"]["ci_runs"])
