"""Audit package 3: the Phase 21 benchmark (v1, 486 documents) read before and after the change.

    python tools/ocr_benchmark.py generate DOCS_DIR
    PYTHONPATH=<code tree> python docs/audit/scripts/package3_benchmark.py DOCS_DIR OUT.json [variant,variant]

This benchmark was written and used in Phase 21, before the missed-line check existed. It is developer-generated and
has been seen before: it shows regressions and whether missed rows now give a warning, not independent accuracy. The
locked v2 hold-out is not run again here.
"""
import collections
import concurrent.futures as cf
import json
import sys
from pathlib import Path

DOCS, OUT = Path(sys.argv[1]), Path(sys.argv[2])
VARIANTS = set(sys.argv[3].split(",")) if len(sys.argv) > 3 else None


def one(c: dict) -> dict:
    sys.path[:0] = ["tools"]
    import evaluate_phase21 as E
    p = E.run_v2((DOCS / c["file"]).read_bytes(), c["file"])
    r = {"case": c["case_id"], "variant": c["variant"], "family": c["family"], "failed": p["failed"],
         "condition": c.get("condition")}
    if c["family"] == "negative":
        return {**r, "negative": True, "rows_offered": len(p["observations"])}
    gt = [o for o in c["gt"]["observations"] if o.get("visible", True)]
    pairs, spurious = E.match(gt, p["observations"])
    unread = (p.get("analysis") or {}).get("unread_lines") or {}
    lines = unread.get("lines") or []
    missing = [g for g, x in pairs if x is None]
    ok = [(g, x) for g, x in pairs if x is not None]
    wrong = [(g, x) for g, x in ok if E.norm_val(g["value"]) != E.norm_val(x["value"])]
    return {**r, "rows": len(gt), "read": len(ok), "missing": len(missing), "not_expected": len(spurious),
            "wrong_value": len(wrong), "wrong_value_not_flagged": sum(not x["needs_review"] for _, x in wrong),
            "wrong_test": sum(x["test_id"] not in (None, g.get("test_id")) for g, x in ok),
            "tests_recognised": sum(x["test_id"] is not None and x["test_id"] == g.get("test_id") for g, x in ok),
            "listed_lines": len(lines), "warned": bool(p["failed"] or lines or unread.get("pictures")),
            "listed": [x["text"] for x in lines][:12], "missing_rows": [[g["name"], g["value"]] for g in missing][:12],
            "not_expected_rows": [[x["name"], x["value"]] for x in spurious][:8]}


if __name__ == "__main__":
    cases = json.loads(Path("evaluation/ocr/manifest_v1.json").read_text())["cases"]
    cases = [c for c in cases if not VARIANTS or c["variant"] in VARIANTS]
    with cf.ProcessPoolExecutor(4) as ex:
        out = list(ex.map(one, cases, chunksize=4))
    tot = {}
    for v in sorted({d["variant"] for d in out}) + ["ALL"]:
        g = [d for d in out if (v == "ALL" or d["variant"] == v) and not d.get("negative")]
        neg = [d for d in out if (v == "ALL" or d["variant"] == v) and d.get("negative")]
        t = collections.Counter()
        for d in g:
            t.update({k: d[k] for k in ("rows", "read", "missing", "not_expected", "wrong_value", "wrong_value_not_flagged",
                                        "wrong_test", "tests_recognised", "listed_lines")})
            t["documents"] += 1
            t["failed"] += bool(d["failed"])
            t["with_missing"] += d["missing"] > 0
            t["with_missing_warned"] += d["missing"] > 0 and d["warned"]
            t["complete"] += d["missing"] == 0
            t["complete_with_listed_lines"] += d["missing"] == 0 and d["listed_lines"] > 0
        t["negatives"], t["negatives_offering_rows"] = len(neg), sum(d["rows_offered"] > 0 for d in neg)
        tot[v] = dict(t)
    OUT.write_text(json.dumps({"benchmark": "manifest_v1 (developer generated, seen before)", "totals": tot,
                               "documents": out}, indent=1) + "\n")
    print(json.dumps(tot, indent=1))
