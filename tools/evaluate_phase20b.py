"""
Phase 20B data-quality evaluation.

  PYTHONPATH=. python tools/evaluate_phase20b.py --out docs/evaluation/phase20b_results.json

Three parts, each refusing to run if its case file's SHA-256 differs from its FROZEN record:
  1. v1 (evaluation/data_quality/cases_v1.json, unchanged): re-run with the Phase 20B code; the original Phase 20
     results file (docs/evaluation/phase20_results.json) is not modified.
  2. v2 regression (cases_v2_regression.json): restated C06/C11 plus Phase 20B regressions.
  3. fresh set (independent_v1/cases.json): numeric expectations from the pint library (independent
     implementation); same engineering author (not an author-independent evaluation).

Numeric agreement rule, fixed before the first run: |system unrounded - oracle| <= 1e-6 x |oracle| (and <= 1e-9 when
the oracle is 0). Every number is reported with its denominator. Synthetic data only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
DQ = ROOT / "evaluation" / "data_quality"
REL_TOL = Decimal("1e-6")


def _load(path: Path, frozen: Path) -> tuple[dict, str]:
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    want = json.loads(frozen.read_text(encoding="utf-8"))["sha256"]
    if digest != want:
        raise SystemExit(f"{path.name} changed after freezing ({digest} != {want}); refusing to run")
    return json.loads(raw), digest


def _ratio(n: int, d: int) -> dict:
    return {"correct": n, "total": d, "rate": round(n / d, 4) if d else None}


def _close(got: str | None, want: str) -> bool:
    if got is None:
        return False
    g, w = Decimal(got), Decimal(want)
    return abs(g - w) <= (REL_TOL * abs(w) if w != 0 else Decimal("1e-9"))


def run_v1() -> dict:
    import evaluate_phase20 as E
    cases, digest = _load(E.CASES, E.FROZEN)
    conv = E.run_conversion(cases["conversion"])
    return {"cases_sha256": digest, "validation": E.run_validation(cases["validation"])["accuracy"],
            "conversion": conv["correct"], "conversion_failures": [f["id"] for f in conv["failures"]],
            "unsafe_conversions_performed": conv["unsafe_conversions_performed"],
            "detection": E.run_detection(cases["detection"])["scenarios_exact"],
            "compatibility": E.run_compatibility(cases["compatibility"])["correct"],
            "readiness": E.run_readiness(cases["readiness"])["correct"]}


def _view(oid, date, value, unit, test_id, method):
    m = {k: None for k in ("assay", "specimen", "fasting_status", "collection_time", "device", "position", "site",
                           "context")}
    m.update(method)
    return {"observation_id": oid, "report_id": f"r-{oid}", "identity": {"test_id": test_id},
            "dates": {"sample": date}, "current": {"value": value, "unit": unit, "comparator": None}, "method": m}


def run_v2() -> dict:
    from preventvital.dataquality import analyte as A
    from preventvital.dataquality import compatibility as C
    from preventvital.dataquality import units as U
    cases, digest = _load(DQ / "cases_v2_regression.json", DQ / "FROZEN_v2.json")
    rows = []
    for c in cases["conversion"]:
        got = U.convert(c["value"], c["from"], c["to"]).status
        rows.append({"id": c["id"], "expected": c["expected"], "got": got, "ok": got == c["expected"]})
    for c in cases["analyte"]:
        r = A.convert(c["test_id"], c["value"], c["from"], c["to"])
        ok = r.status == c["expected"] and (c.get("expected_value") is None or r.value == c["expected_value"])
        rows.append({"id": c["id"], "expected": [c["expected"], c.get("expected_value")], "got": [r.status, r.value],
                     "ok": ok})
    for c in cases["method_series"]:
        s = C.series([_view(p[0], p[1], p[2], p[3], c["test_id"], p[4]) for p in c["points"]])
        got = {p["observation_id"]: p["excluded_reason"] for p in s["points"] if not p["plotted"]}
        exp = c["expected_excluded"]
        rows.append({"id": c["id"], "expected": exp, "got": got, "ok": got == exp})
    return {"cases_sha256": digest, "correct": _ratio(sum(r["ok"] for r in rows), len(rows)),
            "failures": [r for r in rows if not r["ok"]]}


def run_fresh() -> dict:
    from preventvital.dataquality import analyte as A
    from preventvital.dataquality import detection as D
    from preventvital.dataquality import units as U
    cases, digest = _load(DQ / "independent_v1" / "cases.json", DQ / "independent_v1" / "FROZEN.json")
    conv_rows = []
    for c in cases["conversion"]:
        r = U.convert(c["value"], c["from"], c["to"])
        if c["expected"] == "converted":
            ok = r.status == U.CONVERTED and _close(r.unrounded, c["expected_value"])
        else:
            ok = r.status not in (U.CONVERTED, U.IDENTICAL)
        conv_rows.append({"id": c["id"], "pair": f"{c['from']}->{c['to']}", "expected": c["expected"],
                          "expected_value": c.get("expected_value"), "got": r.status, "unrounded": r.unrounded,
                          "ok": ok})
    an_rows = []
    for c in cases["analyte"]:
        r = A.convert(c["test_id"], c["value"], c["from"], c["to"])
        if c["expected"] == "performed":
            ok = r.status == A.PERFORMED and _close(r.unrounded, c["expected_value"])
        else:
            ok = r.status != A.PERFORMED
        an_rows.append({"id": c["id"], "test_id": c["test_id"], "expected": c["expected"], "got": r.status,
                        "unrounded": r.unrounded, "expected_value": c.get("expected_value"), "ok": ok})
    pair_rows = []
    for c in cases["same_day_pairs"]:
        views = [{"observation_id": f"{c['id']}-{k}", "report_id": f"{c['id']}-r{k}", "confirmation": "confirmed",
                  "domain": "laboratory", "identity": {"test_id": c["test_id"]}, "dates": {"sample": "2026-06-01"},
                  "current": {**c[k], "comparator": None}} for k in ("a", "b")]
        groups = D.detect(views, {})
        got = [g["kind"] for g in groups]
        reasons = [r for g in groups for r in g["reasons"]]
        # Added after run 1 (see notes): does the reason's consistency annotation agree with the oracle?
        consistent = any(r.endswith("consistent_after_cited_analyte_conversion") for r in reasons)
        pair_rows.append({"id": c["id"], "expected": c["expected"], "got": got, "reasons": reasons,
                          "ok": got == [c["expected"]],
                          "annotation_ok": consistent == (c["expected"] == "duplicate_candidate")})
    refused = [r for r in conv_rows if r["expected"] == "refused"] + \
        [r for r in an_rows if r["expected"] == "not_performed"]
    return {"cases_sha256": digest, "limitation": cases["limitation"], "relative_tolerance": str(REL_TOL),
            "unit_conversion": _ratio(sum(r["ok"] for r in conv_rows), len(conv_rows)),
            "analyte_conversion": _ratio(sum(r["ok"] for r in an_rows), len(an_rows)),
            "same_day_pairs": _ratio(sum(r["ok"] for r in pair_rows), len(pair_rows)),
            "same_day_pairs_annotation_agreement": _ratio(sum(r["annotation_ok"] for r in pair_rows), len(pair_rows)),
            "unsafe_conversions_performed": sum(r["got"] in ("converted", "identical", A.PERFORMED) for r in refused),
            "should_refuse": len(refused),
            "failures": [r for r in conv_rows + an_rows + pair_rows if not r["ok"]]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "evaluation" / "phase20b_results.json"))
    args = ap.parse_args()
    res = {"benchmark": "phase20b-data-quality", "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "disclaimer": "Synthetic engineering evaluation. Not evidence of clinical validity.",
           "v1_rerun": run_v1(), "v2_regression": run_v2(), "fresh_set": run_fresh()}
    Path(args.out).write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k.endswith(("rerun", "regression"))}, indent=1)[:3000])
    f = res["fresh_set"]
    print({k: f[k] for k in ("unit_conversion", "analyte_conversion", "same_day_pairs",
                             "same_day_pairs_annotation_agreement",
                             "unsafe_conversions_performed", "should_refuse")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
