"""Report-to-report comparison (Phase 22, UX-03/UX-05). Reuses the Phase 20 compatible series: a change is shown only
between two values that series plots in one unit. It is arithmetic and carries no judgement."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from ..core.errors import ApiError
from ..interpretation import service as interp

NOTICE = ("Changes are simple arithmetic between two confirmed values in the same unit. They do not say whether a result "
          "got better or worse. Laboratories can use different methods and ranges.")


def percent_change(prev, cur, unit: str | None) -> dict:
    """Percentage change, or why it is not shown. Never for a unit that is itself a percentage: '6.0 % to 6.6 %' could be
    read as 0.6 or as 10, so only the absolute difference is given."""
    p, c = Decimal(str(prev)), Decimal(str(cur))
    if (unit or "").strip().startswith("%"):
        return {"value": None, "reason": "unit_is_percent"}
    if p <= 0 or c < 0:
        return {"value": None, "reason": "no_meaningful_base"}
    return {"value": str(((c - p) / p * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)), "reason": None}


def _side(o: dict | None) -> dict | None:
    if o is None:
        return None
    return {k: o.get(k) for k in ("observation_id", "value", "comparator", "unit", "reported_range", "printed_flag",
                                  "printed_flag_text", "lab_critical", "comparison", "sample_date", "name_on_report")}


def compare(s: Session, cfg: dict, user_id: str, reports: list) -> dict:
    """`reports`: two reports the caller has already loaded through the ownership check."""
    if reports[0].id == reports[1].id:
        raise ApiError(400, "same_report", "Choose two different reports.")
    if any(r.status != "confirmed" for r in reports):
        raise ApiError(409, "not_confirmed", "Both reports must be confirmed first.")
    sums = [interp.report_summary(s, cfg, user_id, r) for r in reports]
    # oldest first when both dates are known; otherwise the order the person chose
    dates = [x["report"]["sample_date"] for x in sums]
    if all(dates) and dates[0] > dates[1]:
        sums.reverse()
    first, second = sums

    def keyed(x):
        out: dict[str, list[dict]] = {}
        for o in x["observations"]:
            out.setdefault(o["test_id"] or f"name:{(o['name_on_report'] or o['name']).strip().lower()}", []).append(o)
        return out

    ka, kb = keyed(first), keyed(second)
    rows, cache = [], {}
    for key in sorted(set(ka) | set(kb), key=lambda k: (ka.get(k) or kb.get(k))[0]["name"]):
        la, lb = ka.get(key, []), kb.get(key, [])
        a, b = (la[0] if la else None), (lb[0] if lb else None)
        change, reason = None, None
        if not a or not b:
            reason = "only_in_one_report"
        elif len(la) > 1 or len(lb) > 1:
            reason = "repeated_in_report"
        elif not a["test_id"]:
            reason = "test_not_in_catalogue"
        else:
            if key not in cache:
                t = interp.trend(s, user_id, key)
                cache[key] = (t["plot_unit"], {p["observation_id"]: p for p in t["points"]})
            unit, pts = cache[key]
            pa, pb = pts.get(a["observation_id"]), pts.get(b["observation_id"])
            bad = next((p for p in (pa, pb) if p is None or not p["plotted"]), None)
            if pa is None or pb is None or bad:
                reason = (bad or {}).get("excluded_reason") or "not_comparable"
            else:
                va, vb = Decimal(pa["plot_value"]), Decimal(pb["plot_value"])
                change = {"delta": str(vb - va), "unit": unit, "percent": percent_change(va, vb, unit),
                          "first_plot_value": str(va), "second_plot_value": str(vb), "assessment": None}
        rows.append({"key": key, "name": (b or a)["name"], "test_id": (b or a)["test_id"], "first": _side(a),
                     "second": _side(b), "repeats": {"first": len(la), "second": len(lb)}, "change": change,
                     "not_compared_reason": reason,
                     "ranges_differ": bool(a and b and (a["reported_range"] or "") != (b["reported_range"] or ""))})
    return {"first": first["report"], "second": second["report"], "rows": rows, "notice": NOTICE,
            "compared": sum(r["change"] is not None for r in rows), "total": len(rows),
            "lab_critical": [n for x in sums for n in
                             ({"report_id": x["report"]["id"], "name": o["name"], "value": o["value"], "unit": o["unit"],
                               "sample_date": o["sample_date"]} for o in x["observations"] if o["lab_critical"])]}
