"""
Vital Score engine (PR 5): a pure, deterministic function.

    compute(config, observations, population, as_of) -> result

* No database, network, clock or language model. The same inputs always give the same output,
  which is what makes stored snapshots reproducible.
* All arithmetic uses Decimal; results are written as decimal strings.
* Every number that shapes the score (domains, weights, normalisation points, coverage minimums,
  recency window, confidence labels) comes from the configuration. This module contains no medical
  thresholds, weights or penalties.
* Missing data is never scored as poor health: a missing, old, censored or unit-incompatible
  parameter is excluded and the remaining weights are renormalised. If too little is left, the
  domain or overall score is withheld ("insufficient_data") instead of being estimated.
* Without a usable configuration the caller returns `scoring_configuration_unavailable` and no number.
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext

from ..interpretation.engine import _population_check
from ..interpretation.ranges import numeric_value
from ..labs.catalogue import get_catalogue

ENGINE_VERSION = "vital-score-1.0.0"

STATUS_CALCULATED = "calculated"
STATUS_INSUFFICIENT = "insufficient_data"
STATUS_NOT_APPLICABLE = "not_applicable"
STATUS_UNAVAILABLE = "scoring_configuration_unavailable"
STATUSES = (STATUS_CALCULATED, STATUS_INSUFFICIENT, STATUS_NOT_APPLICABLE, STATUS_UNAVAILABLE)

# Why a configured parameter did not contribute. None of these lowers a score.
EXCLUSION_REASONS = {
    "missing": "No confirmed result for this test.",
    "outside_recency_window": "The latest confirmed result is older than the configuration's recency window.",
    "missing_sample_date": "The result has no sample date, so its recency cannot be checked.",
    "future_sample_date": "The sample date is after the calculation date.",
    "censored_value": "The result is a limit (for example '<0.5'), not a measured value.",
    "unit_incompatible": "The result's unit does not match the unit the configuration is defined in.",
    "value_outside_normalization_range": "The value lies outside the range the configuration defines a score for.",
    "not_numeric": "The confirmed value is not a number.",
}

MISSING_DATA_NOTE = (
    "Parameters without a usable confirmed result were excluded and the remaining weights renormalised. "
    "Missing data is never counted as a poor result."
)
LIMITATIONS = (
    "A score summarises the listed inputs using one specific configured formula. It is not a diagnosis "
    "and does not say whether you are healthy or unwell.",
    "A change in the score does not by itself mean your health improved or worsened.",
    "Only confirmed laboratory results are used. Symptoms, medicines, history and examination are not.",
)


def _d(x) -> Decimal:
    return Decimal(str(x))


def _q(x: Decimal | None, places: int) -> str | None:
    if x is None:
        return None
    return str(x.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def _parse_date(v) -> date | None:
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v)[:10]) if v else None
    except ValueError:
        return None


def _value_in(obs: dict, unit: str) -> Decimal | None:
    """The observation's value in the parameter's unit, or None. No conversions are invented here:
    either the printed unit already is the parameter unit, or the lab module's catalogue conversion
    (canonical value) is in that unit."""
    cat = get_catalogue()
    if obs.get("unit") and cat.resolve_unit(obs["unit"]) == unit and numeric_value(obs.get("value")):
        return _d(obs["value"])
    if obs.get("canonical_unit") == unit and numeric_value(obs.get("canonical_value")):
        return _d(obs["canonical_value"])
    return None


def normalize(norm: dict, value: Decimal, scale_min: Decimal, scale_max: Decimal) -> Decimal | None:
    """Map a value to a score with the configured method. None = no score defined for this value."""
    if norm["method"] == "piecewise_linear":
        pts = [(_d(x), _d(y)) for x, y in norm["points"]]
        if value < pts[0][0] or value > pts[-1][0]:
            if norm.get("outside_range", "exclude") != "clamp":
                return None
            return pts[0][1] if value < pts[0][0] else pts[-1][1]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:], strict=False):
            if x0 <= value <= x1:
                return y0 + (y1 - y0) * (value - x0) / (x1 - x0)
        return None  # pragma: no cover - unreachable for validated points
    for b in norm["bands"]:
        lo, hi = b.get("low"), b.get("high")
        if lo is not None:
            lo = _d(lo)
            if value < lo or (value == lo and not b.get("low_inclusive", True)):
                continue
        if hi is not None:
            hi = _d(hi)
            if value > hi or (value == hi and not b.get("high_inclusive", False)):
                continue
        return _d(b["score"])
    return None


def _pick(observations: list[dict], test_id: str, as_of: date, max_age_days: int) -> tuple[dict | None, str | None]:
    """Newest confirmed result for the test (by sample date, then confirmation time) and an exclusion reason.

    The newest result is used even if it cannot be scored: silently falling back to an older value would hide
    the latest one."""
    rows = [o for o in observations if o.get("test_id") == test_id]
    if not rows:
        return None, "missing"
    dated = [o for o in rows if _parse_date(o.get("sample_date"))]
    if not dated:
        return rows[0], "missing_sample_date"
    usable = [o for o in dated if _parse_date(o["sample_date"]) <= as_of]
    if not usable:
        return max(dated, key=lambda o: (o["sample_date"], o.get("confirmed_at") or "")), "future_sample_date"
    obs = max(usable, key=lambda o: (o["sample_date"], o.get("confirmed_at") or "", o.get("observation_id") or ""))
    if (as_of - _parse_date(obs["sample_date"])).days > max_age_days:
        return obs, "outside_recency_window"
    return obs, None


def _input_view(obs: dict | None) -> dict | None:
    if obs is None:
        return None
    return {k: obs.get(k) for k in ("observation_id", "report_id", "test_id", "value", "comparator", "unit",
                                    "canonical_value", "canonical_unit", "sample_date")}


def _confidence_label(bands: list[dict], coverage: Decimal) -> str | None:
    label, best = None, None
    for b in bands:
        m = _d(b["min_coverage"])
        if coverage >= m and (best is None or m > best):
            label, best = b["label"], m
    return label


def compute(config: dict, observations: list[dict], population: dict, as_of: date) -> dict:
    """Score `observations` (confirmed lab results) with one validated configuration (JSON form)."""
    with localcontext() as ctx:
        ctx.prec = 28
        return _compute(config, observations, population, as_of)


def _compute(config: dict, observations: list[dict], population: dict, as_of: date) -> dict:
    places = int(config["scale"]["decimal_places"])
    smin, smax = _d(config["scale"]["min"]), _d(config["scale"]["max"])
    md = config["missing_data"]
    base = {
        "engine_version": ENGINE_VERSION,
        "as_of": as_of.isoformat(),
        "formula_id": config["formula_id"],
        "formula_version": config["version"],
        "scale": config["scale"],
        "overall_score": None,
        "domains": [],
        "parameters": [],
        "coverage": None,
        "confidence": None,
        "missing_parameters": [],
        "explanation": [],
        "missing_data_note": MISSING_DATA_NOTE,
        "limitations": list(LIMITATIONS) + list(config.get("limitations") or []),
    }

    pop_problem = _population_check(config["population"], population)
    if pop_problem:
        reason = "population_unknown" if pop_problem == "rule_population_unknown" else "population_not_applicable"
        base.update(
            status=STATUS_NOT_APPLICABLE,
            status_reason=reason,
            explanation=[
                "This scoring formula is defined for: " + config["population"]["description"] + ". "
                + ("Your profile does not contain the information needed to check this."
                   if reason == "population_unknown" else "Your profile is outside that group.")
                + " No score was calculated."
            ],
        )
        return base

    max_age = int(config["recency"]["max_age_days"])
    params_out: list[dict] = []
    by_domain: dict[str, list[dict]] = {d["id"]: [] for d in config["domains"]}
    for p in config["parameters"]:
        obs, reason = _pick(observations, p["test_id"], as_of, max_age)
        value = score = None
        if reason is None:
            if obs.get("comparator"):
                reason = "censored_value"
            elif not numeric_value(obs.get("value")) and not numeric_value(obs.get("canonical_value")):
                reason = "not_numeric"
            else:
                value = _value_in(obs, p["unit"])
                if value is None:
                    reason = "unit_incompatible"
                else:
                    score = normalize(p["normalization"], value, smin, smax)
                    if score is None:
                        reason = "value_outside_normalization_range"
        entry = {
            "parameter_id": p["id"],
            "label": p.get("label") or get_catalogue().tests[p["test_id"]].name,
            "test_id": p["test_id"],
            "domain": p["domain"],
            "unit": p["unit"],
            "configured_weight": p["weight"],
            "used": score is not None,
            "excluded_reason": reason,
            "excluded_explanation": EXCLUSION_REASONS.get(reason) if reason else None,
            "input": _input_view(obs),
            "value_used": str(value) if score is not None else None,
            "sample_age_days": (as_of - _parse_date(obs["sample_date"])).days
            if obs and _parse_date(obs.get("sample_date")) and reason not in ("future_sample_date",) else None,
            "_score": score,
            "parameter_score": None,
            "weight_share_in_domain": None,
            "contribution_to_domain": None,
            "contribution_to_overall": None,
        }
        params_out.append(entry)
        by_domain[p["domain"]].append(entry)

    total_dw = sum(_d(d["weight"]) for d in config["domains"])
    domains_out, weighted_cov = [], Decimal(0)
    for d in config["domains"]:
        items = by_domain[d["id"]]
        all_w = sum((_d(e["configured_weight"]) for e in items), Decimal(0))
        used = [e for e in items if e["used"]]
        used_w = sum((_d(e["configured_weight"]) for e in used), Decimal(0))
        cov = used_w / all_w if all_w else Decimal(0)
        weighted_cov += _d(d["weight"]) / total_dw * cov
        dscore = None
        if used and cov >= _d(md["min_domain_coverage"]):
            dscore = sum((_d(e["configured_weight"]) / used_w * e["_score"] for e in used), Decimal(0))
            for e in used:
                share = _d(e["configured_weight"]) / used_w
                e["_share"] = share
        domains_out.append({
            "domain_id": d["id"],
            "label": d["label"],
            "configured_weight": d["weight"],
            "parameters_configured": len(items),
            "parameters_used": len(used),
            "coverage": cov,
            "_score": dscore,
            "status": STATUS_CALCULATED if dscore is not None else (
                "no_parameters_configured" if not items else STATUS_INSUFFICIENT),
        })

    scored = [x for x in domains_out if x["_score"] is not None]
    scored_w = sum((_d(x["configured_weight"]) for x in scored), Decimal(0))
    overall = None
    enough = (weighted_cov >= _d(md["min_overall_coverage"]) and len(scored) >= int(md["min_scored_domains"]))
    if scored and enough:
        overall = sum((_d(x["configured_weight"]) / scored_w * x["_score"] for x in scored), Decimal(0))

    dshare = {x["domain_id"]: (_d(x["configured_weight"]) / scored_w) for x in scored} if overall is not None else {}
    for e in params_out:
        sc = e.pop("_score")
        share = e.pop("_share", None)
        if sc is None:
            continue
        e["parameter_score"] = _q(sc, places)
        if share is not None:
            e["weight_share_in_domain"] = _q(share, 4)
            e["contribution_to_domain"] = _q(share * sc, places)
            if e["domain"] in dshare:
                e["contribution_to_overall"] = _q(dshare[e["domain"]] * share * sc, places)
    for x in domains_out:
        sc = x.pop("_score")
        x["score"] = _q(sc, places)
        x["coverage"] = _q(x["coverage"], 4)
        x["weight_share_in_overall"] = _q(dshare[x["domain_id"]], 4) if x["domain_id"] in dshare else None

    used_n = sum(e["used"] for e in params_out)
    status = STATUS_CALCULATED if overall is not None else STATUS_INSUFFICIENT
    base.update(
        status=status,
        status_reason=None if overall is not None else "coverage_below_configured_minimum",
        overall_score=_q(overall, places),
        domains=domains_out,
        parameters=params_out,
        coverage={
            "method": "weighted_input_coverage",
            "value": _q(weighted_cov, 4),
            "parameters_used": used_n,
            "parameters_configured": len(params_out),
            "domains_scored": len(scored),
            "domains_configured": len(domains_out),
            "min_overall_coverage": md["min_overall_coverage"],
            "min_domain_coverage": md["min_domain_coverage"],
        },
        confidence={
            "method": config["confidence"]["method"],
            "coverage": _q(weighted_cov, 4),
            "label": _confidence_label(config["confidence"].get("bands") or [], weighted_cov),
            "label_source": "configuration" if config["confidence"].get("bands") else None,
        },
        missing_parameters=[
            {"parameter_id": e["parameter_id"], "label": e["label"], "domain": e["domain"],
             "reason": e["excluded_reason"], "explanation": e["excluded_explanation"]}
            for e in params_out if not e["used"]
        ],
    )
    base["explanation"] = explain(base)
    return base


def explain(res: dict) -> list[str]:
    """Deterministic plain-language description of how the number was produced. No health judgments."""
    cov = res["coverage"]
    pct = (_d(cov["value"]) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    out = [
        f"{cov['parameters_used']} of {cov['parameters_configured']} configured laboratory parameters had a "
        f"usable confirmed result (weighted input coverage {pct}%).",
    ]
    if res["overall_score"] is not None:
        out.append(
            f"The overall score is the weighted average of {cov['domains_scored']} scored domain(s), using the "
            f"weights in formula {res['formula_id']} version {res['formula_version']}."
        )
    else:
        out.append(
            "No overall score was produced because the usable data is below the minimum coverage this formula "
            "requires. This is a data gap, not a health assessment."
        )
    for d in res["domains"]:
        if d["score"] is None and d["status"] == STATUS_INSUFFICIENT:
            out.append(f"{d['label']}: not scored ({d['parameters_used']} of {d['parameters_configured']} "
                       "parameters available).")
    contributors = sorted(
        (e for e in res["parameters"] if e["contribution_to_overall"] is not None),
        key=lambda e: (-_d(e["contribution_to_overall"]), e["parameter_id"]),
    )
    for e in contributors:
        out.append(
            f"{e['label']} ({e['domain']}): parameter score {e['parameter_score']}, weight share "
            f"{e['weight_share_in_domain']} of its domain, contributing {e['contribution_to_overall']} points."
        )
    if res["missing_parameters"]:
        out.append(MISSING_DATA_NOTE)
    return out
