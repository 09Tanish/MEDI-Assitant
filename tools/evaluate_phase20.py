"""
Phase 20 data-quality benchmark (frozen synthetic cases: evaluation/data_quality/cases_v1.json).

  PYTHONPATH=. python tools/evaluate_phase20.py --out docs/evaluation/phase20_results.json

Refuses to run if the case file's SHA-256 differs from evaluation/data_quality/FROZEN.json. Every number is reported
with its denominator. Synthetic data only; the results say nothing about clinical validity.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
import tempfile
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
CASES = ROOT / "evaluation" / "data_quality" / "cases_v1.json"
FROZEN = ROOT / "evaluation" / "data_quality" / "FROZEN.json"


def _ratio(n: int, d: int) -> dict:
    return {"correct": n, "total": d, "rate": round(n / d, 4) if d else None}


def _prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    return {"tp": tp, "fp": fp, "fn": fn, "precision": None if p is None else round(p, 4),
            "recall": None if r is None else round(r, 4)}


def run_validation(cases):
    from preventvital.dataquality import model as M
    rows, per = [], {}
    for c in cases:
        got = M.validate(c["obs"])["status"]
        rows.append({"id": c["id"], "expected": c["expected"], "got": got, "ok": got == c["expected"]})
    statuses = sorted({r["expected"] for r in rows} | {r["got"] for r in rows})
    for st in statuses:
        tp = sum(r["expected"] == st and r["got"] == st for r in rows)
        fp = sum(r["expected"] != st and r["got"] == st for r in rows)
        fn = sum(r["expected"] == st and r["got"] != st for r in rows)
        per[st] = _prf(tp, fp, fn)
    valid = [r for r in rows if r["expected"] == "valid"]
    return {"accuracy": _ratio(sum(r["ok"] for r in rows), len(rows)), "per_status": per,
            "false_rejection_of_valid": {"rejected": sum(r["got"] != "valid" for r in valid),
                                         "valid_cases": len(valid)},
            "failures": [r for r in rows if not r["ok"]]}


def run_conversion(cases):
    from preventvital.dataquality import units as U
    rows = []
    for c in cases:
        conv = U.convert(c["value"], c["from"], c["to"])
        ok = conv.status == c["expected"]
        if ok and c["unrounded_prefix"] is not None:
            ok = (conv.unrounded or "").startswith(c["unrounded_prefix"])
        rows.append({"id": c["id"], "expected": c["expected"], "got": conv.status, "unrounded": conv.unrounded,
                     "shown": conv.value, "ok": ok})
    refused = [r for r in rows if r["expected"] != "converted" and r["expected"] != "identical"]
    return {"correct": _ratio(sum(r["ok"] for r in rows), len(rows)),
            "unsafe_conversions_performed": sum(r["got"] in ("converted", "identical") for r in refused),
            "should_refuse": len(refused), "failures": [r for r in rows if not r["ok"]]}


def run_detection(cases):
    from preventvital.dataquality import detection as D
    dup = {"tp": 0, "fp": 0, "fn": 0}
    con = {"tp": 0, "fp": 0, "fn": 0}
    rows, repeats_flagged, repeat_cases = [], 0, 0
    for c in cases:
        got = sorted([g["kind"], g["test_id"]] for g in D.detect(c["views"], c["report_hmac"]))
        exp = sorted(c["expected"])
        for bucket, kinds in ((dup, ("duplicate_upload", "duplicate_candidate")), (con, ("conflict",))):
            g = Counter(tuple(x) for x in got if x[0] in kinds)
            e = Counter(tuple(x) for x in exp if x[0] in kinds)
            matched = sum((g & e).values())
            bucket["tp"] += matched
            bucket["fp"] += sum(g.values()) - matched
            bucket["fn"] += sum(e.values()) - matched
        if not exp:
            repeat_cases += 1
            repeats_flagged += bool(got)
        rows.append({"id": c["id"], "expected": exp, "got": got, "ok": got == exp})
    return {"scenarios_exact": _ratio(sum(r["ok"] for r in rows), len(rows)),
            "duplicates": _prf(**dup), "conflicts": _prf(**con),
            "no_issue_scenarios_wrongly_flagged": {"flagged": repeats_flagged, "scenarios": repeat_cases},
            "failures": [r for r in rows if not r["ok"]]}


def run_compatibility(cases):
    from preventvital.dataquality import compatibility as C
    rows = []
    for c in cases:
        got = C.compare(c["a"], c["b"], required_method=tuple(c["required_method"]))
        rows.append({"id": c["id"], "expected": c["expected"], "got": got["result"], "reason": got.get("reason"),
                     "ok": got["result"] == c["expected"]})
    joined_wrongly = sum(r["expected"] != "compatible" and r["expected"] != "compatible_after_verified_conversion"
                         and r["got"] in ("compatible", "compatible_after_verified_conversion") for r in rows)
    return {"correct": _ratio(sum(r["ok"] for r in rows), len(rows)),
            "unsafe_compatible_verdicts": joined_wrongly, "failures": [r for r in rows if not r["ok"]]}


def run_missing(cases, now):
    from preventvital.dataquality import model as M
    rows = []
    for c in cases:
        if c["type"] == "value":
            got = {"kind": M.classify_value_text(c["value"])["kind"]}
            ok = got == c["expected"]
        else:
            got = M.freshness(c["dates"], now=now, recency_rule=c["rule"])
            exp = dict(c["expected"])
            not_status = exp.pop("date_status_not", None)
            ok = all(got.get(k) == v for k, v in exp.items()) and (
                not_status is None or got["date_status"] != not_status)
            got = {k: got.get(k) for k in ("date_status", "age_days", "too_old")}
        rows.append({"id": c["id"], "expected": c["expected"], "got": got, "ok": ok})
    return {"correct": _ratio(sum(r["ok"] for r in rows), len(rows)), "failures": [r for r in rows if not r["ok"]]}


def run_readiness(cases):
    from preventvital.dataquality import readiness as R
    rows = []
    for c in cases:
        got = R.assess_row(c["row"], c["operation"], c["exclusions"])
        rows.append({"id": c["id"], "operation": c["operation"], "expected": c["expected"], "got": got,
                     "ok": sorted(got) == sorted(c["expected"])})
    wrongly_eligible = sum(bool(r["expected"]) and not r["got"] for r in rows)
    return {"correct": _ratio(sum(r["ok"] for r in rows), len(rows)),
            "ineligible_rows_passed_as_eligible": wrongly_eligible, "failures": [r for r in rows if not r["ok"]]}


def run_end_to_end(cases):
    """Disposable app in a temporary directory, synthetic users and synthetic reports (tools/lab_samples.py)."""
    import logging
    from app import create_app
    from preventvital.dataquality import readiness, service
    from preventvital.dataquality.models import LabAmendment
    from preventvital.core.errors import ApiError
    from preventvital.labs import service as labs
    from sqlalchemy import func, select
    from tests.foundation.conftest import Api
    from tests.interpretation.conftest import confirm_report
    from tests.labs.conftest import consented

    logging.disable(logging.WARNING)
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        app = create_app(db_path=f"{tmp}/pv.db", env="testing", overrides={"KNOWLEDGE_DIR": f"{tmp}/k"})
        a, b = Api(app), Api(app)
        consented(a)
        consented(b)
        _rid, ids = confirm_report(a)
        oid = ids["glucose_fasting"]
        uid = a.get("/api/v1/auth/me").get_json()["user"]["id"]
        dq = "/api/v1/data-quality"
        out["E01"] = b.get(f"{dq}/observations/{oid}/history").status_code
        out["E02"] = app.test_client().get(f"{dq}/summary").status_code
        # E05: the same file again
        confirm_report(a)
        out["E05"] = a.get("/api/v1/labs/trends/glucose_fasting").get_json()["plotted_count"]
        # E06: a conflicting third upload; Vital Score readiness must exclude every conflicting glucose value
        confirm_report(a, corrections={"glucose_fasting": {"value": "140", "reason": "synthetic conflict"}})
        factory = app.extensions["preventvital"].db.session_factory
        with app.test_request_context():
            with factory() as s:
                rows = labs.confirmed_history(s, uid, "glucose_fasting")
                kept, _rep = readiness.filter_rows(s, uid, rows, "vital_score")
        out["E06"] = "excluded" if not kept and rows else f"kept {len(kept)} of {len(rows)}"
        # E04: two writers at version 0
        with app.test_request_context():
            s1, s2 = factory(), factory()
            try:
                service.amend(s1, uid, oid, {"value": "105", "reason": "first", "expected_version": 0})
                s1.commit()
                try:
                    service.amend(s2, uid, oid, {"value": "107", "reason": "second", "expected_version": 0})
                    out["E04"] = "both committed"
                except ApiError as exc:
                    out["E04"] = exc.status
            finally:
                s1.close()
                s2.close()
        # E07: error bodies never echo values
        bad = a.post(f"{dq}/observations/{oid}/amendments", {"value": "123456", "reason": "x", "expected_version": 0})
        out["E07"] = "no_values" if "123456" not in bad.get_data(as_text=True) else "value echoed"
        # E03: withdraw lab consent
        assert a.post("/api/v1/me/consents/lab_report_processing/withdraw", {}).status_code == 200
        status = a.get(f"{dq}/summary").get_json()["laboratory"]["status"]
        with factory() as s:
            left = s.scalar(select(func.count()).select_from(LabAmendment).where(LabAmendment.user_id == uid))
        out["E03"] = "erased" if status == "not_authorized" and left == 0 else f"status={status} amendments={left}"
        app.extensions["preventvital"].db.dispose()
    logging.disable(logging.NOTSET)
    rows = [{"id": c["id"], "expected": c["expected"], "got": out.get(c["id"]), "ok": out.get(c["id"]) == c["expected"]}
            for c in cases]
    return {"correct": _ratio(sum(r["ok"] for r in rows), len(rows)), "results": rows}


def run_latency():
    from preventvital.dataquality import detection as D
    views, hm = [], {}
    tests = ["glucose_fasting", "hba1c", "ldl_cholesterol", "hdl_cholesterol", "triglycerides", "creatinine"]
    for r in range(100):            # 100 synthetic reports x 6 tests = 600 observations, 20 sample dates
        rid = f"r{r}"
        hm[rid] = f"h{r % 80}"       # 20 re-uploaded files
        for t in tests:
            views.append({"observation_id": f"{rid}-{t}", "report_id": rid, "domain": "laboratory",
                          "confirmation": "confirmed", "identity": {"test_id": t},
                          "dates": {"sample": f"2026-{1 + r % 10:02d}-{1 + r % 2:02d}", "confirmation": None},
                          "current": {"value": str(100 + (r % 7)), "unit": "mg/dL", "comparator": None}})
    times = []
    for _ in range(20):
        t0 = time.perf_counter()
        D.detect(views, hm)
        times.append((time.perf_counter() - t0) * 1000)
    return {"detect_600_observations_ms": {"median": round(statistics.median(times), 2),
                                           "max": round(max(times), 2), "runs": len(times)},
            "note": "Single process on the build container; indicative only."}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "evaluation" / "phase20_results.json"))
    args = ap.parse_args()
    raw = CASES.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
    if digest != frozen["sha256"]:
        print(f"case file changed after freezing ({digest} != {frozen['sha256']}); refusing to run")
        return 2
    cases = json.loads(raw)
    now = datetime.fromisoformat(cases["now"])
    res = {"benchmark": cases["benchmark"], "version": cases["version"], "cases_sha256": digest,
           "run_at": datetime.now().astimezone().isoformat(timespec="seconds"),
           "disclaimer": "Synthetic engineering benchmark. Not evidence of clinical validity.",
           "validation": run_validation(cases["validation"]),
           "conversion": run_conversion(cases["conversion"]),
           "detection": run_detection(cases["detection"]),
           "compatibility": run_compatibility(cases["compatibility"]),
           "missing_and_freshness": run_missing(cases["missing_and_freshness"], now),
           "readiness": run_readiness(cases["readiness"]),
           "end_to_end": run_end_to_end(cases["end_to_end"]),
           "latency": run_latency()}
    Path(args.out).write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    summary = {k: (v.get("accuracy") or v.get("correct") or v.get("scenarios_exact")) for k, v in res.items()
               if isinstance(v, dict) and k not in ("latency",)}
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
