"""Historical comparison readiness (DQ-09) with method checks (DQ-12). Pure functions.

Results:
  compatible                        same test identity, same unit, comparable value kinds
  compatible_after_verified_conversion  same dimension; the registry converts exactly from UCUM definitions
  uncertain                         a conversion depends on the analyte or assay and is not verified, or the test
                                    identity was matched approximately
  incompatible                      different test, dimension, value kind or a recorded method difference
  insufficient_information          a value, unit, date or identity is missing

Never: a trend line through incompatible or uncertain points; a current reference interval applied to an old
result (each point keeps the range printed on its own report); a label of improvement or deterioration.
"""
from __future__ import annotations

from . import model as M
from . import units as U

COMPATIBLE = "compatible"
COMPATIBLE_CONVERTED = "compatible_after_verified_conversion"
UNCERTAIN = "uncertain"
INCOMPATIBLE = "incompatible"
INSUFFICIENT = "insufficient_information"
RESULTS = (COMPATIBLE, COMPATIBLE_CONVERTED, UNCERTAIN, INCOMPATIBLE, INSUFFICIENT)
COMPAT_VERSION = "dq-compat-1.0.0"


def compare(a: dict, b: dict, *, required_method: tuple[str, ...] = ()) -> dict:
    ia, ib = a.get("identity") or {}, b.get("identity") or {}
    ca, cb = a.get("current") or {}, b.get("current") or {}
    if not ia.get("test_id") or not ib.get("test_id"):
        return {"result": INSUFFICIENT, "reason": "test_identity_unknown"}
    if ia["test_id"] != ib["test_id"]:
        return {"result": INCOMPATIBLE, "reason": "different_tests"}
    ka, kb = M.classify_value_text(ca.get("value"))["kind"], M.classify_value_text(cb.get("value"))["kind"]
    if "missing" in (ka, kb) or "not_measured" in (ka, kb):
        return {"result": INSUFFICIENT, "reason": "value_missing"}
    if "invalid" in (ka, kb):
        return {"result": INSUFFICIENT, "reason": "value_not_readable"}
    if (ka == "qualitative") != (kb == "qualitative"):
        return {"result": INCOMPATIBLE, "reason": "qualitative_and_quantitative"}
    meth = M.method_compatible(a.get("method") or {}, b.get("method") or {}, required=required_method)
    if meth["status"] == "method_incompatible":
        return {"result": INCOMPATIBLE, "reason": f"method_differs:{meth['field']}"}
    if meth["status"] == "method_unknown":
        return {"result": UNCERTAIN, "reason": f"method_not_recorded:{meth['field']}"}
    approx = "fuzzy" in (ia.get("mapping_method"), ib.get("mapping_method"))
    if ka == "qualitative":
        return {"result": UNCERTAIN if approx else COMPATIBLE, "reason": "approximate_name_match" if approx else None}
    if not ca.get("unit") or not cb.get("unit"):
        return {"result": INSUFFICIENT, "reason": "unit_missing"}
    status, ua, ub = U.classify_pair(ca["unit"], cb["unit"])
    if status == U.UNSUPPORTED_UNIT:
        return {"result": UNCERTAIN, "reason": "unit_not_in_registry"}
    if status == U.IDENTICAL:
        res = COMPATIBLE
        reason = None
    elif status == U.CONVERTED:
        res, reason = COMPATIBLE_CONVERTED, f"exact_ucum_conversion:{ua.code}->{ub.code}"
    elif status == U.ANALYTE_SPECIFIC:
        return {"result": UNCERTAIN, "reason": "unit_conversion_not_verified"}
    else:
        return {"result": INCOMPATIBLE, "reason": status}
    if approx:
        return {"result": UNCERTAIN, "reason": "approximate_name_match"}
    return {"result": res, "reason": reason}


def _kind(cur: dict) -> str:
    k = M.classify_value_text(cur.get("value"))["kind"]
    return "censored" if k == "quantitative" and cur.get("comparator") else k


def series(views: list[dict], *, exclusions: dict[str, str] | None = None,
           preferred_unit: str | None = None) -> dict:
    """Plot-ready points for ONE test: oldest first, one plot unit, only verified-compatible points plotted.

    The plot unit is the most frequent registry unit among usable points. A point in another unit is plotted only
    after an exact, UCUM-derived conversion. Excluded points stay listed with a reason."""
    exclusions = exclusions or {}
    pts = sorted(views, key=lambda v: ((v.get("dates") or {}).get("sample") or "",
                                       (v.get("dates") or {}).get("confirmation") or "", v.get("observation_id")))
    counts: dict[str, int] = {}
    reg = U.get_registry()
    for v in pts:
        u = reg.resolve((v.get("current") or {}).get("unit"))
        if u and _kind(v["current"]) == "quantitative" and v["observation_id"] not in exclusions:
            counts[u.code] = counts.get(u.code, 0) + 1
    pref = reg.resolve(preferred_unit) if preferred_unit else None
    plot_unit = pref.code if pref and pref.code in counts else (
        max(sorted(counts), key=lambda k: counts[k]) if counts else None)
    out = []
    for v in pts:
        cur = v.get("current") or {}
        p = {"observation_id": v["observation_id"], "report_id": v.get("report_id"),
             "sample_date": (v.get("dates") or {}).get("sample"), "value_as_reported": cur.get("value"),
             "unit_as_reported": cur.get("unit"), "comparator": cur.get("comparator"),
             "reported_range": cur.get("reference_range_text"), "plotted": False, "plot_value": None,
             "compatibility": None, "excluded_reason": None, "transformation": None}
        kind = _kind(cur)
        if v["observation_id"] in exclusions:
            p["excluded_reason"] = exclusions[v["observation_id"]]
        elif not p["sample_date"]:
            p["excluded_reason"] = "missing_sample_date"
        elif kind == "censored":
            p["excluded_reason"] = "censored_value"
        elif kind != "quantitative":
            p["excluded_reason"] = "not_a_quantitative_value"
        elif plot_unit is None or reg.resolve(cur.get("unit")) is None:
            p["excluded_reason"] = "unit_unknown"
        else:
            conv = U.convert(cur.get("value"), cur.get("unit"), plot_unit)
            if conv.status in (U.IDENTICAL, U.CONVERTED):
                p.update(plotted=True, plot_value=conv.value,
                         compatibility=COMPATIBLE if conv.status == U.IDENTICAL else COMPATIBLE_CONVERTED,
                         transformation=None if conv.status == U.IDENTICAL else conv.transformation())
            else:
                p["excluded_reason"] = ("unit_conversion_not_verified" if conv.status == U.ANALYTE_SPECIFIC
                                        else "unit_not_comparable")
        out.append(p)
    return {"plot_unit": plot_unit, "points": out, "plotted_count": sum(p["plotted"] for p in out),
            "excluded_count": sum(not p["plotted"] for p in out), "compatibility_version": COMPAT_VERSION}
