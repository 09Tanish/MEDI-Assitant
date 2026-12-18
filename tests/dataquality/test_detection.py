"""DQ-06, 07, 09: pure detection and compatibility on synthetic views."""
from __future__ import annotations

from preventvital.dataquality import compatibility as C
from preventvital.dataquality import detection as D
from preventvital.dataquality import model as M


def v(oid, rid, value="104", unit="mg/dL", test="glucose_fasting", sample="2026-03-12", comparator=None,
      confirmation="confirmed", conf_at=None, method=None, mapping="exact"):
    return {"observation_id": oid, "report_id": rid, "domain": "laboratory", "confirmation": confirmation,
            "current": {"value": value, "unit": unit, "comparator": comparator},
            "identity": {"test_id": test, "mapping_method": mapping},
            "dates": {"sample": sample, "confirmation": conf_at or oid}, "method": M.method_of(method)}


def fp(g):
    return g["kind"] + ":" + ",".join(g["observation_ids"])


def test_duplicate_upload_candidate_conflict_and_repeat():
    views = [v("a", "r1"), v("b", "r2"), v("c", "r3"), v("d", "r4", value="140"), v("e", "r5", sample="2026-04-01"),
             v("f", "r6", unit="g/L", value="1.04", test="glucose_fasting", sample="2026-05-01"),
             v("g", "r7", sample="2026-05-01")]
    groups = D.detect(views, {"r1": "H1", "r2": "H1", "r3": "H3", "r4": "H4"})
    kinds = sorted((g["kind"], tuple(g["observation_ids"])) for g in groups)
    assert ("duplicate_upload", ("a", "b")) in kinds
    # r2 counts once with r1, so the remaining documents are r1 (104), r3 (104), r4 (140): a conflict
    assert ("conflict", ("a", "c", "d")) in kinds
    # 1.04 g/L equals 104 mg/dL exactly by UCUM prefixes: a duplicate candidate, not a conflict
    assert ("duplicate_candidate", ("f", "g")) in kinds
    assert not any("e" in g["observation_ids"] for g in groups)        # a different date is a legitimate repeat


def test_unconfirmed_and_undated_results_are_never_grouped():
    views = [v("a", "r1"), v("b", "r2", confirmation="unconfirmed"), v("c", "r3", sample=None)]
    assert D.detect(views, {}) == []


def test_exclusions_without_and_with_decisions():
    groups = [{"kind": "duplicate_candidate", "observation_ids": ["a", "b"]},
              {"kind": "conflict", "observation_ids": ["c", "d"]}]
    assert D.effective_exclusions(groups, {}, fp) == {"b": "duplicate_record", "c": "conflicting_records",
                                                      "d": "conflicting_records"}
    dec = {fp(groups[0]): {"decision": "confirmed_duplicate", "kept_observation_id": "b"},
           fp(groups[1]): {"decision": "conflict_kept_with_exclusion", "kept_observation_id": "d"}}
    assert D.effective_exclusions(groups, dec, fp) == {"a": "duplicate_record", "c": "excluded_by_user_review"}
    dec = {fp(groups[1]): {"decision": "distinct_measurements"}}
    assert D.effective_exclusions(groups, dec, fp) == {"b": "duplicate_record"}


def test_compatibility_results():
    a = v("a", "r1")
    assert C.compare(a, v("b", "r2", value="98"))["result"] == C.COMPATIBLE
    assert C.compare(a, v("b", "r2", unit="g/L", value="0.98"))["result"] == C.COMPATIBLE_CONVERTED
    assert C.compare(a, v("b", "r2", unit="mmol/L", value="5.4"))["result"] == C.UNCERTAIN
    assert C.compare(a, v("b", "r2", test="hba1c"))["result"] == C.INCOMPATIBLE
    assert C.compare(a, v("b", "r2", value="Positive"))["result"] == C.INCOMPATIBLE
    assert C.compare(a, v("b", "r2", unit=None))["result"] == C.INSUFFICIENT
    assert C.compare(a, v("b", "r2", test=None))["result"] == C.INSUFFICIENT
    assert C.compare(a, v("b", "r2", mapping="fuzzy"))["result"] == C.UNCERTAIN
    assert C.compare(v("a", "r1", method={"specimen": "serum"}),
                     v("b", "r2", method={"specimen": "whole blood"}))["result"] == C.INCOMPATIBLE
    assert C.compare(a, v("b", "r2"), required_method=("assay",))["result"] == C.UNCERTAIN
    for res in (C.compare(a, v("b", "r2")),):
        assert res["result"] in C.RESULTS


def test_series_never_joins_incompatible_points():
    views = [v("a", "r1", sample="2026-01-01"), v("b", "r2", unit="mmol/L", value="5.5", sample="2026-02-01"),
             v("c", "r3", unit="g/L", value="1.10", sample="2026-03-01"),
             v("d", "r4", value="0.5", comparator="<", sample="2026-04-01"), v("e", "r5", sample=None),
             v("f", "r6", value="IU", unit="widgets", sample="2026-05-01")]
    s = C.series(views, preferred_unit="mg/dL")
    pts = {p["observation_id"]: p for p in s["points"]}
    assert s["plot_unit"] == "mg/dL"
    assert pts["a"]["plotted"] and pts["a"]["plot_value"] == "104"
    assert not pts["b"]["plotted"] and pts["b"]["excluded_reason"] == "unit_conversion_not_verified"
    assert pts["c"]["plotted"] and pts["c"]["plot_value"] == "110" and pts["c"]["transformation"]["exact"]
    assert pts["d"]["excluded_reason"] == "censored_value"
    assert pts["e"]["excluded_reason"] == "missing_sample_date"
    assert pts["f"]["excluded_reason"] == "not_a_quantitative_value"
    assert pts["a"]["reported_range"] is None   # each point keeps only its own printed range
