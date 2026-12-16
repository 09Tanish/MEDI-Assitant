"""Change control (Phase 9B)."""

from __future__ import annotations

from tools import change_control as cc


def test_repository_matches_the_change_control_baseline():
    assert cc.check() == []


def test_an_unrecorded_change_is_detected():
    base = cc.load()
    current = dict(cc.fingerprints())
    current["preventvital/knowledge/claim_checks.py"] = "0" * 64
    assert any("claim_checks.py" in p for p in cc.check(base, current))


def test_records_need_regression_evidence_and_review_status():
    base = cc.load()
    bad = {**base, "records": base["records"] + [{"change_id": "CHG-2026-999", "approval_status": "auto"}]}
    probs = cc.check(bad, cc.fingerprints())
    assert any("regression_evidence" in p for p in probs) and any("approval_status" in p for p in probs)
