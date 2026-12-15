"""
Health risk evaluation engine (PR 6): a pure, deterministic function.

    evaluate_rule(rule, observations, population, as_of, terminology_verified) -> evaluation

* No database, network, clock or language model; Decimal arithmetic; same inputs -> same output.
* Rules are validated declarative trees (config.Node). Nothing is executed or eval'd.
* Three-valued logic: every comparison is true, false or unknown. Unknown comes from missing,
  old, censored, conflicting, unit-incompatible, method-less or unverified-terminology inputs,
  and is NEVER read as normal: an unknown outcome is `insufficient_data`, never `rule_not_matched`.
* States: rule_matched, rule_not_matched, insufficient_data, not_applicable. The service adds
  clinical_configuration_unavailable when no usable rule exists.
* A non-match only says this one rule's conditions were not met. It is not evidence of no risk.
* No probabilities, no diagnoses, no follow-up intervals except the rule's own approved guidance.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, localcontext

from ..interpretation.engine import _population_check
from ..interpretation.ranges import numeric_value
from ..labs.catalogue import get_catalogue

ENGINE_VERSION = "risk-engine-1.0.0"

MATCHED, NOT_MATCHED = "rule_matched", "rule_not_matched"
INSUFFICIENT, NOT_APPLICABLE = "insufficient_data", "not_applicable"
UNAVAILABLE = "clinical_configuration_unavailable"
STATES = (MATCHED, NOT_MATCHED, INSUFFICIENT, NOT_APPLICABLE, UNAVAILABLE)

REASONS = {
    "missing": "No confirmed result for this test.",
    "missing_sample_date": "The result has no sample date, so its recency cannot be checked.",
    "future_sample_date": "The sample date is after the evaluation date.",
    "outside_recency_window": "The latest confirmed result is older than this rule allows.",
    "conflicting_observations": "Two confirmed results for this test on the same sample date disagree.",
    "terminology_mismatch": "The result's terminology code does not match the code this rule requires.",
    "terminology_mapping_unverified": "This rule needs a terminology-approved test mapping; the lab catalogue's "
                                      "mappings have not been verified yet.",
    "method_not_recorded": "This rule needs a specific laboratory method, and the method is not recorded.",
    "censored_value": "The result is a limit (for example '<0.5'), not a measured value.",
    "not_numeric": "The confirmed value is not a number.",
    "unit_incompatible": "The result's unit is not the unit this rule is defined in and cannot be converted.",
    "interpretation_unavailable": "No deterministic interpretation could be made for this result.",
    "insufficient_history": "This rule needs more confirmed results over time than are available.",
    "population_fact_unknown": "The rule applies to a specific group (age, sex or pregnancy) and the needed "
                               "information is not recorded.",
}
NOT_MATCHED_NOTE = ("This rule's conditions were not met by the results available. That is not evidence that you "
                    "have no health risk, and other conditions or tests may still matter.")
INSUFFICIENT_NOTE = ("The rule could not be evaluated with the information available. Missing information is never "
                     "treated as normal.")
LIMITATIONS = (
    "A risk flag is a pattern in your confirmed results that an approved rule marks for follow-up. It is not a "
    "diagnosis.",
    "Only confirmed laboratory results and the profile facts the rule needs are used. Symptoms, medicines, "
    "history and examination are not.",
)
_OP_TEXT = {"lt": "<", "le": "≤", "gt": ">", "ge": "≥", "eq": "="}


def _d(x) -> Decimal:
    return Decimal(str(x))


def _date(v) -> date | None:
    try:
        return date.fromisoformat(str(v)[:10]) if v else None
    except ValueError:
        return None


def _value_in(obs: dict, unit: str) -> Decimal | None:
    """Value in the rule's unit: printed unit already matches, or the lab module's catalogue-converted value."""
    if obs.get("unit") and get_catalogue().resolve_unit(obs["unit"]) == unit and numeric_value(obs.get("value")):
        return _d(obs["value"])
    if obs.get("canonical_unit") == unit and numeric_value(obs.get("canonical_value")):
        return _d(obs["canonical_value"])
    return None


def _cmp(value: Decimal, op: str, ref: Decimal) -> bool:
    return {"lt": value < ref, "le": value <= ref, "gt": value > ref, "ge": value >= ref, "eq": value == ref}[op]


def _key(o: dict):
    return (o.get("sample_date") or "", o.get("confirmed_at") or "", o.get("observation_id") or "")


def resolve(spec: dict, observations: list[dict], as_of: date, terminology_verified: bool) -> dict:
    """Select the newest confirmed result for one declared observation and say whether it can be used."""
    rows = [o for o in observations if o.get("test_id") == spec["test_id"]]
    out = {"ref": spec["ref"], "test_id": spec["test_id"], "required": spec["required"], "unit": spec["unit"],
           "selected": None, "value": None, "status": "usable", "reason": None}
    if not rows:
        return {**out, "status": "unusable", "reason": "missing"}
    dated = [o for o in rows if _date(o.get("sample_date"))]
    if not dated:
        return {**out, "selected": rows[0], "status": "unusable", "reason": "missing_sample_date"}
    past = [o for o in dated if _date(o["sample_date"]) <= as_of]
    if not past:
        return {**out, "selected": max(dated, key=_key), "status": "unusable", "reason": "future_sample_date"}
    sel = max(past, key=_key)
    out["selected"] = sel
    same_day = [o for o in past if o["sample_date"] == sel["sample_date"]]
    if len({(_value_in(o, spec["unit"]), o.get("comparator"), o.get("value")) for o in same_day}) > 1:
        return {**out, "status": "unusable", "reason": "conflicting_observations"}
    reason = None
    if (as_of - _date(sel["sample_date"])).days > spec["max_age_days"]:
        reason = "outside_recency_window"
    elif spec.get("loinc") and sel.get("loinc") != spec["loinc"]:
        reason = "terminology_mismatch"
    elif spec.get("require_verified_terminology") and not terminology_verified:
        reason = "terminology_mapping_unverified"
    elif spec.get("method"):
        reason = "method_not_recorded"  # observations do not record the laboratory method in this phase
    if reason:
        return {**out, "status": "unusable", "reason": reason}
    # The observation itself is usable; numeric comparisons additionally need a plain number in the rule's unit.
    if sel.get("comparator"):
        out["value_reason"] = "censored_value"
    elif not numeric_value(sel.get("value")) and not numeric_value(sel.get("canonical_value")):
        out["value_reason"] = "not_numeric"
    else:
        v = _value_in(sel, spec["unit"])
        if v is None:
            out["value_reason"] = "unit_incompatible"
        else:
            out["value"] = v
    return out


def _label(test_id: str) -> str:
    t = get_catalogue().tests.get(test_id)
    return t.name if t else test_id


class _Eval:
    def __init__(self, specs, resolved, observations, as_of, terminology_verified):
        self.specs, self.res, self.obs = specs, resolved, observations
        self.as_of, self.tv = as_of, terminology_verified
        self.unknown_refs: set[str] = set()

    def node(self, n: dict) -> dict:
        if n.get("all") is not None or n.get("any") is not None:
            kind = "all" if n.get("all") is not None else "any"
            kids = [self.node(c) for c in n[kind]]
            vals = [k["result"] for k in kids]
            if kind == "all":
                res = False if False in vals else (None if None in vals else True)
            else:
                res = True if True in vals else (None if None in vals else False)
            return {"type": kind, "result": res, "children": kids}
        kind = next(k for k in ("compare", "between", "interpretation", "repeated") if n.get(k) is not None)
        leaf = n[kind]
        r = self.res[leaf["obs"]]
        spec = self.specs[leaf["obs"]]
        label = _label(spec["test_id"])
        out = {"type": kind, "obs": leaf["obs"], "test_id": spec["test_id"], "result": None, "reason": None}
        if kind == "repeated":
            return {**out, **self._repeated(leaf, spec, label)}
        if r["status"] != "usable":
            self.unknown_refs.add(leaf["obs"])
            return {**out, "reason": r["reason"],
                    "description": f"{label}: not evaluated ({REASONS[r['reason']].rstrip('.').lower()})"}
        if kind == "interpretation":
            state = (r["selected"].get("interpretation") or {}).get("result_state")
            if not state or state in ("unknown", "insufficient_information"):
                if state not in leaf["states"]:
                    self.unknown_refs.add(leaf["obs"])
                    return {**out, "reason": "interpretation_unavailable",
                            "description": f"{label}: interpretation unavailable"}
            res = state in leaf["states"]
            return {**out, "result": res, "observed": state,
                    "description": f"{label} interpretation is {state.replace('_', ' ')} "
                                   f"(rule needs: {', '.join(s.replace('_', ' ') for s in leaf['states'])})"}
        if r["value"] is None:
            self.unknown_refs.add(leaf["obs"])
            reason = r.get("value_reason") or "not_numeric"
            return {**out, "reason": reason, "description": f"{label}: not evaluated ({REASONS[reason].rstrip('.')})"}
        v, u = r["value"], spec["unit"]
        if kind == "compare":
            res = _cmp(v, leaf["op"], _d(leaf["value"]))
            desc = f"{label} {v} {u} {_OP_TEXT[leaf['op']]} {leaf['value']} {u}"
        else:
            lo_ok = v >= _d(leaf["low"]) if leaf["low_inclusive"] else v > _d(leaf["low"])
            hi_ok = v <= _d(leaf["high"]) if leaf["high_inclusive"] else v < _d(leaf["high"])
            res = lo_ok and hi_ok
            desc = (f"{label} {v} {u} in {'[' if leaf['low_inclusive'] else '('}{leaf['low']}, {leaf['high']}"
                    f"{']' if leaf['high_inclusive'] else ')'} {u}")
        return {**out, "result": res, "observed": str(v), "unit": u, "description": f"{desc}: {'yes' if res else 'no'}"}

    def _repeated(self, leaf, spec, label) -> dict:
        start = self.as_of.toordinal() - leaf["within_days"]
        window = [o for o in self.obs if o.get("test_id") == spec["test_id"] and _date(o.get("sample_date"))
                  and start <= _date(o["sample_date"]).toordinal() <= self.as_of.toordinal()]
        base_problem = None
        if spec.get("loinc") and any(o.get("loinc") != spec["loinc"] for o in window):
            base_problem = "terminology_mismatch"
        elif spec.get("require_verified_terminology") and not self.tv:
            base_problem = "terminology_mapping_unverified"
        elif spec.get("method"):
            base_problem = "method_not_recorded"
        desc_rule = f"at least {leaf['min_count']} results {_OP_TEXT[leaf['op']]} {leaf['value']} {spec['unit']} " \
                    f"within {leaf['within_days']} days"
        if base_problem:
            self.unknown_refs.add(leaf["obs"])
            return {"reason": base_problem, "description": f"{label}: {desc_rule}: not evaluated"}
        sat = unk = 0
        used = []
        for o in sorted(window, key=_key):
            v = None if o.get("comparator") else _value_in(o, spec["unit"])
            if v is None:
                unk += 1
                continue
            ok = _cmp(v, leaf["op"], _d(leaf["value"]))
            sat += ok
            used.append({"observation_id": o.get("observation_id"), "sample_date": o.get("sample_date"),
                         "value": str(v), "satisfies": ok})
        if sat >= leaf["min_count"]:
            res, reason = True, None
        elif sat + unk >= leaf["min_count"] or len(window) < leaf["min_count"]:
            res, reason = None, "insufficient_history"
            self.unknown_refs.add(leaf["obs"])
        else:
            res, reason = False, None
        return {"result": res, "reason": reason, "history": used,
                "description": f"{label}: {desc_rule}: {sat} found" + ("" if res is not None else " (insufficient)")}


def evaluate_rule(rule: dict, observations: list[dict], population: dict, as_of: date,
                  terminology_verified: bool = False) -> dict:
    with localcontext() as ctx:
        ctx.prec = 28
        return _evaluate(rule, observations, population, as_of, terminology_verified)


def _evaluate(rule: dict, observations: list[dict], population: dict, as_of: date, tv: bool) -> dict:
    conf = rule["config"]
    base = {
        "rule_id": rule["rule_id"], "version": rule["version"], "checksum": rule["checksum"],
        "category": conf["category"], "title": conf["title"], "mode": rule["mode"],
        "engine_version": ENGINE_VERSION, "as_of": as_of.isoformat(), "state": None, "state_reason": None,
        "flag_label": None, "conditions": None, "matched_conditions": [], "supporting_observations": [],
        "missing_information": [], "clinical_references": conf["clinical_references"],
        "population": conf["population"]["description"],
        "limitations": list(LIMITATIONS) + list(conf["limitations"]), "follow_up_guidance": [], "note": None,
        "approver_name": rule.get("approver_name"), "approval_date": rule.get("approval_date"),
    }
    pop = _population_check(conf["population"], population)
    if pop == "rule_population_not_applicable":
        return {**base, "state": NOT_APPLICABLE, "state_reason": "population_not_applicable",
                "note": "This rule applies to a group that does not include your recorded age or sex."}
    if pop == "rule_population_unknown":
        return {**base, "state": INSUFFICIENT, "state_reason": "population_fact_unknown", "note": INSUFFICIENT_NOTE,
                "missing_information": [{"ref": None, "test_id": None, "label": "Profile facts", "required": True,
                                         "reason": "population_fact_unknown",
                                         "explanation": REASONS["population_fact_unknown"]}]}
    specs = {o["ref"]: o for o in conf["observations"]}
    resolved = {ref: resolve(spec, observations, as_of, tv) for ref, spec in specs.items()}
    ev = _Eval(specs, resolved, observations, as_of, tv)
    tree = ev.node(conf["condition"])
    result = tree["result"]
    required_gap = [ref for ref, r in resolved.items() if r["required"] and
                    (r["status"] != "usable" or ref in ev.unknown_refs)]
    if conf["missing_data"]["policy"] == "required_present" and required_gap:
        state, reason = INSUFFICIENT, "required_observation_unusable"
    elif result is True:
        state, reason = MATCHED, None
    elif result is False:
        state, reason = NOT_MATCHED, None
    else:
        state, reason = INSUFFICIENT, "conditions_undetermined"
    support = []
    for ref, r in resolved.items():
        sel = r["selected"]
        if sel is None:
            continue
        support.append({
            "ref": ref, "test_id": r["test_id"], "label": _label(r["test_id"]),
            "observation_id": sel.get("observation_id"), "report_id": sel.get("report_id"),
            "value_as_reported": sel.get("value"), "comparator": sel.get("comparator"),
            "unit_as_reported": sel.get("unit"), "value_used": str(r["value"]) if r["value"] is not None else None,
            "rule_unit": r["unit"], "sample_date": sel.get("sample_date"), "usable": r["status"] == "usable",
            "interpretation_state": (sel.get("interpretation") or {}).get("result_state"),
        })
    missing = []
    for ref, r in resolved.items():
        why = r["reason"] if r["status"] != "usable" else (r.get("value_reason") if ref in ev.unknown_refs else None)
        if why is None and ref in ev.unknown_refs:
            why = "insufficient_history"
        if why:
            missing.append({"ref": ref, "test_id": r["test_id"], "label": _label(r["test_id"]),
                            "required": r["required"], "reason": why, "explanation": REASONS[why]})
    out = {**base, "state": state, "state_reason": reason, "conditions": tree, "supporting_observations": support,
           "missing_information": missing,
           "matched_conditions": [leaf["description"] for leaf in _leaves(tree) if leaf["result"] is True]}
    if state == MATCHED:
        out["flag_label"] = conf["flag_label"]
        out["follow_up_guidance"] = list(conf["follow_up_guidance"])
    elif state == NOT_MATCHED:
        out["note"] = NOT_MATCHED_NOTE
    else:
        out["note"] = INSUFFICIENT_NOTE
    return out


def _leaves(tree: dict):
    if tree["type"] in ("all", "any"):
        for c in tree["children"]:
            yield from _leaves(c)
    else:
        yield tree
