"""Duplicate and conflict detection across confirmed laboratory reports (DQ-06, DQ-07). Pure functions.

A "measurement event" here is (test identity, sample date). Laboratory reports carry the sample DATE only (no
time), so two results for the same test on the same day from different documents are either the same result
uploaded twice, or two genuine measurements on one day. The detector never decides that silently:

  duplicate_upload      the same file (keyed content HMAC) was uploaded more than once -> same result, certain
  duplicate_candidate   different files, identical value, comparator and unit (or an exactly convertible unit with
                        an equal value) -> probably the same result; needs the user's review
  conflict              different files, different value/unit/comparator for the same event -> needs review

Results on DIFFERENT dates are legitimate repeats and are never grouped. Results without a sample date cannot be
placed in an event and are reported as incomplete, not as duplicates. Nothing is deleted, merged or averaged.
"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from ..measures import units as U

DETECTOR_VERSION = "dq-detect-1.1.0"


def _event_key(v: dict) -> tuple | None:
    tid = (v.get("identity") or {}).get("test_id")
    sample = (v.get("dates") or {}).get("sample")
    if not tid or not sample:
        return None
    return tid, sample


def _same_result(a: dict, b: dict) -> tuple[bool, str | None]:
    ca, cb = a.get("current") or {}, b.get("current") or {}
    if (ca.get("comparator") or None) != (cb.get("comparator") or None):
        return False, "comparator_differs"
    va, vb = U.parse_decimal(ca.get("value")), U.parse_decimal(cb.get("value"))
    ua, ub = U.get_registry().resolve(ca.get("unit")), U.get_registry().resolve(cb.get("unit"))
    if va is None or vb is None:  # qualitative results compare as printed text
        same = str(ca.get("value") or "").strip().lower() == str(cb.get("value") or "").strip().lower()
        return same, None if same else "value_differs"
    if ua is not None and ub is not None and ua.code == ub.code:
        return (va == vb), None if va == vb else "value_differs"
    if ua is None or ub is None:
        same_text = (ca.get("unit") or "").strip().lower() == (cb.get("unit") or "").strip().lower()
        if same_text:
            return (va == vb), None if va == vb else "value_differs"
        return False, "unit_differs"
    conv = U.convert(ca.get("value"), ua.code, ub.code)
    if conv.status == U.CONVERTED and conv.exact and Decimal(conv.unrounded) == vb:
        return True, "equal_after_exact_unit_conversion"
    if conv.status == U.ANALYTE_SPECIFIC:
        from ..measures import analyte as A  # Phase 20B: cited molar mass; a hint for the user's review only
        chk = A.consistent_within_reported_precision((a.get("identity") or {}).get("test_id"), ca.get("value"),
                                                     ua.code, cb.get("value"), ub.code)
        if chk["status"] == A.PERFORMED:
            # Until the analyte registry is clinically approved, a cited conversion may only ANNOTATE the conflict:
            # treating the pair as a duplicate would count one result once (an exclusion) on unapproved evidence.
            if A.registry()["clinical_use"] == "approved":
                return (True, "consistent_after_cited_analyte_conversion") if chk["consistent"] else \
                    (False, "value_differs_after_cited_analyte_conversion")
            return False, ("unit_differs_consistent_after_cited_analyte_conversion" if chk["consistent"]
                           else "unit_differs_value_differs_after_cited_analyte_conversion")
    return False, "unit_differs" if conv.status != U.CONVERTED else "value_differs"


def detect(views: list[dict], report_hmac: dict[str, str | None]) -> list[dict]:
    """Groups of confirmed lab observations needing review. `report_hmac` maps report id -> content HMAC."""
    buckets: dict[tuple, list[dict]] = defaultdict(list)
    for v in views:
        if v.get("confirmation") != "confirmed" or v.get("domain") != "laboratory":
            continue
        k = _event_key(v)
        if k:
            buckets[k].append(v)
    groups: list[dict] = []
    for (tid, sample), items in sorted(buckets.items()):
        reports = {i["report_id"] for i in items}
        if len(reports) < 2:
            continue  # within one report the confirmation step already blocks duplicates and conflicts
        # 1. identical files uploaded again
        by_hmac: dict[str, list[dict]] = defaultdict(list)
        for i in items:
            h = report_hmac.get(i["report_id"])
            if h:
                by_hmac[h].append(i)
        upload_dups = [g for g in by_hmac.values() if len({x["report_id"] for x in g}) > 1]
        covered = set()
        for g in upload_dups:
            if not all(_same_result(g[0], x)[0] for x in g[1:]):
                continue  # same file, but the confirmed values now differ (a correction): treated as a conflict
            ids = sorted(x["observation_id"] for x in g)
            # UX-03: the copy confirmed first is the one that counts, the same one the reports page names
            first = min(g, key=lambda x: (x["dates"].get("confirmation") or "", x["report_id"]))
            covered.update(x["report_id"] for x in g[1:])
            groups.append({"kind": "duplicate_upload", "test_id": tid, "sample_date": sample,
                           "observation_ids": ids, "report_ids": sorted({x["report_id"] for x in g}),
                           "reasons": ["same_file_uploaded_again"], "default_kept_observation_id": first["observation_id"]})
        # 2. remaining documents: one representative per report (an uploaded duplicate counts once)
        reps: dict[str, dict] = {}
        for i in sorted(items, key=lambda x: (x["dates"].get("confirmation") or "", x["observation_id"])):
            if i["report_id"] in covered:
                continue
            reps.setdefault(i["report_id"], i)
        rep_list = list(reps.values())
        if len(rep_list) < 2:
            continue
        first = rep_list[0]
        verdicts = [_same_result(first, other) for other in rep_list[1:]]
        ids = sorted(x["observation_id"] for x in rep_list)
        if all(same for same, _ in verdicts):
            base = ("same_test_same_sample_date_consistent_value"
                    if any(r == "consistent_after_cited_analyte_conversion" for _, r in verdicts)
                    else "same_test_same_sample_date_same_value")
            reasons = sorted({r for _, r in verdicts if r} | {base})
            groups.append({"kind": "duplicate_candidate", "test_id": tid, "sample_date": sample,
                           "observation_ids": ids, "report_ids": sorted(reps), "reasons": reasons})
        else:
            reasons = sorted({r for same, r in verdicts if not same and r})
            groups.append({"kind": "conflict", "test_id": tid, "sample_date": sample, "observation_ids": ids,
                           "report_ids": sorted(reps), "reasons": reasons or ["values_differ"]})
    return groups


def effective_exclusions(groups: list[dict], decisions: dict[str, dict], fingerprint) -> dict[str, str]:
    """observation id -> reason code for results that reliance operations must not use (or must count once).

    `decisions` maps a group fingerprint to its latest decision {decision, kept_observation_id}. Without a
    decision: duplicates count once (the earliest-sorted id is kept, nothing is deleted) and conflicting records
    are all excluded until the user reviews them."""
    out: dict[str, str] = {}
    for g in groups:
        d = decisions.get(fingerprint(g)) or {}
        dec = d.get("decision")
        ids = g["observation_ids"]
        if dec == "distinct_measurements":
            continue
        if g["kind"] in ("duplicate_upload", "duplicate_candidate"):
            keep = d.get("kept_observation_id") if dec == "confirmed_duplicate" else None
            keep = keep if keep in ids else g.get("default_kept_observation_id") or ids[0]
            for i in ids:
                if i != keep:
                    out.setdefault(i, "duplicate_record")
        else:
            if dec == "conflict_kept_with_exclusion" and d.get("kept_observation_id") in ids:
                for i in ids:
                    if i != d["kept_observation_id"]:
                        out[i] = "excluded_by_user_review"
            else:
                for i in ids:
                    out[i] = "conflicting_records"
    return out
