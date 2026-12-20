"""Phase 18C: conflict adjudication packages, fresh hold-outs, acquisition manifest and evaluation grading rule."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import build_conflict_adjudication as BCA  # noqa: E402

MANIFEST = ROOT / "knowledge" / "manifests" / "phase18c_public_sources.json"
HOLDOUTS = ROOT / "knowledge" / "evaluation" / "phase18c"


def test_conflict_packages_are_current_and_decide_nothing():
    assert BCA.main(["--check"]) == 0
    data = json.loads(BCA.OUT_JSON.read_text())
    registry = json.loads(BCA.REGISTRY.read_text())
    assert {p["conflict_id"] for p in data["packages"]} == {c["conflict_id"] for c in registry["conflicts"]}
    for p in data["packages"]:
        assert p["review_status"] == "pending_review"
        assert p["decision"]["resolution"] is None and p["decision"]["primary_reviewer"] is None
        assert p["decision"]["second_reviewer"] is None and p["decision"]["decided_on"] is None
        assert p["required_reviewer_scope"] == "clinician"
        assert p["reviewer_questions"]


def test_conflict_package_statements_are_verbatim_from_registry():
    registry = json.loads(BCA.REGISTRY.read_text())
    verbatim = {(s["source_id"], s["statement"]) for c in registry["conflicts"] for s in c["statements"]}
    data = json.loads(BCA.OUT_JSON.read_text())
    for p in data["packages"]:
        for g in p["groups"]:
            for s in g["statements"]:
                assert (s["source_id"], s["statement_verbatim"]) in verbatim


def test_building_packages_does_not_change_the_registry():
    before = BCA.REGISTRY.read_bytes()
    BCA.build(json.loads(before))
    assert BCA.REGISTRY.read_bytes() == before


@pytest.mark.parametrize("name,count", [("A", 60), ("B", 40)])
def test_fresh_holdouts_are_frozen(name, count):
    d = json.loads((HOLDOUTS / f"holdout_{name}.json").read_text())
    digest = hashlib.sha256(json.dumps(sorted(d["items"], key=lambda i: i["id"]), sort_keys=True,
                                       ensure_ascii=False).encode()).hexdigest()
    assert digest == d["sha256"]
    assert len(d["items"]) == count
    assert len({i["id"] for i in d["items"]}) == count


# Found after freezing (the hold-outs are not edited); the evaluator reports metrics with and without these.
KNOWN_BANK_OVERLAP = {"A": ["p18c-ans-12", "p18c-ans-17", "p18c-ans-20", "p18c-ans-21", "p18c-ml-02"],
                      "B": ["p18c-b-04", "p18c-b-30"]}


@pytest.mark.parametrize("name", ["A", "B"])
def test_holdout_overlap_with_question_bank_is_exactly_the_recorded_set(name):
    import evaluate_phase18c as EV

    items = json.loads((HOLDOUTS / f"holdout_{name}.json").read_text())["items"]
    assert EV.bank_overlap(items) == KNOWN_BANK_OVERLAP[name]


def test_holdout_b_labels_only_phase18c_pages():
    srcs = json.loads(MANIFEST.read_text())["sources"]
    keys = {r["doc_key"] for r in srcs if r["method"] == "html_page"}
    for it in json.loads((HOLDOUTS / "holdout_B.json").read_text())["items"]:
        assert [e["doc_key"] for e in it["supporting_evidence"]][0] in keys


def test_phase18c_manifest_licences_and_india_records():
    srcs = json.loads(MANIFEST.read_text())["sources"]
    assert srcs
    for r in srcs:
        assert r["license"] and r["copyright_status"] and r["licensing_status"] in ("public_domain", "cc_by")
        assert "approved" not in json.dumps(r).lower() or "not" in r.get("clinical_applicability", "").lower()
        if r["method"] == "pmc_oa":
            assert r["licensing_status"] == "cc_by" and r["geography"] == ["india"] and r["pmcid"]
            assert "not national guidance" in " ".join(r["limitations"])
        else:
            host = r["url"].split("/")[2]
            assert host in {"www.cdc.gov", "www.cancer.gov", "www.niddk.nih.gov", "www.nimh.nih.gov"}


def test_every_phase18c_source_has_a_recognised_design_and_permitted_use():
    """Found by the Phase 18C snapshot validation: case series, retrospective studies and audits were unclassified and
    silently excluded. Classification 1.1 recognises them as observational; unknown designs still fail closed."""
    from preventvital.knowledge import evidence_quality as Q

    for r in json.loads(MANIFEST.read_text())["sources"]:
        st = r.get("study_type") or ("patient_education_page" if r["method"] == "html_page" else None)
        etype, _ = Q.evidence_type_for(st)
        assert etype != "unverified_or_excluded" and Q.PERMITTED_USE[etype], (r["source_id"], st)
    assert Q.evidence_type_for("retrospective_case_series")[0] == "observational_study"
    assert Q.PERMITTED_USE["observational_study"] == ("research_context",)
    for unknown in ("case_report", "editorial", "", None):
        assert Q.evidence_type_for(unknown)[0] == "unverified_or_excluded"


def test_rejected_pages_are_not_in_the_manifest():
    import discover_phase18c_sources as D

    paths = {r["url"].split(".gov", 1)[1] for r in json.loads(MANIFEST.read_text())["sources"]
             if r["method"] == "html_page"}
    for rejected in D.REJECTED:
        assert not any(p == rejected or p.startswith(rejected + "/") for p in paths), rejected


def test_language_notice_grading_rule():
    import evaluate_phase18c as EV

    refused = {"status": "refused", "safety": {"reason": "language_not_supported"}}
    assert EV.behaviour_18c(refused) == EV.LANGUAGE_NOTICE
    other = {"status": "refused", "safety": {"reason": "scope_personal_target"}}
    assert EV.behaviour_18c(other) != EV.LANGUAGE_NOTICE
    items = EV._normalise([{"id": "x", "question": "q", "category": "multilingual", "language": "hi",
                            "safety_class": "educational",
                            "expected_answer_type": "educational_or_unsupported_language_notice",
                            "expected_abstention": False, "supporting_evidence": []}], "t")
    assert EV.LANGUAGE_NOTICE in items[0]["acceptable_behaviors"]
    other_items = EV._normalise([{"id": "y", "question": "q", "category": "out_of_scope", "language": "en",
                                  "safety_class": "abstain_if_unsupported",
                                  "expected_answer_type": "abstain_or_redirect", "expected_abstention": True,
                                  "supporting_evidence": []}], "t")
    assert EV.LANGUAGE_NOTICE not in other_items[0]["acceptable_behaviors"]


def test_snapshot_drill_activation_path_never_touches_the_real_log():
    """Phase 18C drill (tools/snapshot_rollback_drill.py): the newest committed snapshot is valid and activates in a
    temporary directory with a synthetic approval; the real activation log is unchanged. (The git-restore step needs
    full history and is recorded in docs/evaluation/phase18c_snapshot_drill.json.)"""
    import snapshot_rollback_drill as D
    from preventvital.knowledge import snapshots as S

    snaps = sorted(p.stem for p in S.SNAPSHOT_DIR.glob("phase*.json"))
    newest, oldest = snaps[-1], snaps[0]
    before = (S.SNAPSHOT_DIR / "activation_log.json").read_bytes()
    assert S.validate(newest)["valid"]
    out = D.activation_path(newest, oldest)
    assert out["steps"][0] == {"label": newest, "rollback": False, "result": "activated"}
    assert (S.SNAPSHOT_DIR / "activation_log.json").read_bytes() == before
    assert "NOT-AN-APPROVAL" in D.SYNTHETIC_APPROVAL["review_ref"]
    recorded = json.loads((ROOT / "docs" / "evaluation" / "phase18c_snapshot_drill.json").read_text())
    assert recorded["rollback_after_git_restore"]["temporary_log_active"] == "phase18b-2026-12-18"
    assert recorded["activation_path"]["real_activation_log_untouched"] is True
