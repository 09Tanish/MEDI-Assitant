"""
Preventive program eligibility and prioritization engine (PR 7): pure, deterministic functions.

    evaluate_program(program, observations, risk, vital_score, population, as_of,
                     terminology_verified, interests) -> result
    prioritize(policy, results) -> selection

* No database, network, clock or language model. Decimal arithmetic. Same inputs, same output.
* Observation leaves (compare, between, interpretation, repeated), result selection, recency, unit,
  censoring and conflict handling and the three-valued logic are the PR 6 risk engine's own code
  (risk.engine.resolve and risk.engine._Eval); this module adds only the risk_flag and vital_score leaves.
* States: eligible, not_eligible, insufficient_information, not_applicable, configuration_unavailable.
  Unknown is never read as "not eligible" and missing data is never read as normal.
* Clinical eligibility and the user's stated interests are separate outputs: interests never change
  eligibility, and eligibility never claims a user is interested.
* Prioritization only orders programs the user is ELIGIBLE for, by an approved explicit list; no scores,
  no weights, at most one primary, documented tie-break (program id, then version).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, localcontext

from ..interpretation.engine import _population_check
from ..risk import engine as risk_engine
from ..risk.engine import REASONS as RISK_REASONS
from ..risk.engine import _label, _leaves, resolve

ENGINE_VERSION = "program-engine-1.0.0"

ELIGIBLE, NOT_ELIGIBLE = "eligible", "not_eligible"
INSUFFICIENT, NOT_APPLICABLE = "insufficient_information", "not_applicable"
UNAVAILABLE = "configuration_unavailable"
STATES = (ELIGIBLE, NOT_ELIGIBLE, INSUFFICIENT, NOT_APPLICABLE, UNAVAILABLE)

REASONS = {
    **RISK_REASONS,
    "risk_evaluation_unavailable": "No risk evaluation with usable rules is available.",
    "risk_evaluation_not_approved": "Only clinician-approved risk rules can support a real program's eligibility.",
    "risk_rule_unavailable": "The risk rule this program reads is not active.",
    "risk_rule_version_mismatch": "The active risk rule version differs from the version this program requires.",
    "risk_rule_insufficient_data": "The risk rule this program reads could not be evaluated.",
    "vital_score_unavailable": "No Vital Score is available.",
    "vital_score_not_approved": "The Vital Score methodology is not clinically approved, so it cannot be used.",
    "vital_score_insufficient": "The Vital Score could not be calculated from the available results.",
}

NOT_ELIGIBLE_NOTE = ("The program's eligibility criteria were not met by the information available. That is not an "
                     "assessment of your health, and you can still choose to join its educational content.")
EXCLUDED_NOTE = ("An exclusion listed by this program's approved criteria applies, so it is not suggested for you. "
                 "Talk to your doctor if you are unsure which programs suit you.")
INSUFFICIENT_NOTE = ("Eligibility could not be decided with the information available. Missing information is never "
                     "treated as normal.")
UNAVAILABLE_NOTE = ("This is a general educational program. No approved eligibility criteria exist for it, so "
                    "PreventVital makes no personal eligibility claim.")
NOT_APPLICABLE_NOTE = "This program is written for a group that does not include your recorded age or sex."
LIMITATIONS = (
    "Eligibility for an educational program is not a diagnosis and does not replace advice from your doctor.",
    "Programs offer education and reminders only; they do not prescribe treatment, diets or exercise plans.",
)


def _d(x) -> Decimal:
    return Decimal(str(x))


def _resolve_risk(spec: dict, risk: dict, program_mode: str) -> dict:
    out = {"ref": spec["ref"], "rule_id": spec["rule_id"], "required": spec["required"], "status": "usable",
           "reason": None, "risk_state": None, "rule_version": None, "evaluation_id": risk.get("evaluation_id")}
    if not risk.get("mode"):
        return {**out, "status": "unusable", "reason": "risk_evaluation_unavailable"}
    if program_mode == "approved" and risk["mode"] != "approved":
        return {**out, "status": "unusable", "reason": "risk_evaluation_not_approved"}
    r = (risk.get("results") or {}).get(spec["rule_id"])
    if r is None:
        return {**out, "status": "unusable", "reason": "risk_rule_unavailable"}
    out.update(risk_state=r["state"], rule_version=r["version"], rule_checksum=r.get("checksum"),
               supporting_observations=r.get("supporting_observations", []))
    if spec.get("version") and r["version"] != spec["version"]:
        return {**out, "status": "unusable", "reason": "risk_rule_version_mismatch"}
    if r["state"] not in (risk_engine.MATCHED, risk_engine.NOT_MATCHED, risk_engine.NOT_APPLICABLE):
        return {**out, "status": "unusable", "reason": "risk_rule_insufficient_data"}
    return out


def _resolve_score(spec: dict | None, score: dict | None, program_mode: str) -> dict | None:
    if spec is None:
        return None
    out = {"required": spec["required"], "status": "usable", "reason": None, "value": None,
           "snapshot_id": (score or {}).get("snapshot_id"), "mode": (score or {}).get("mode")}
    if not score or score.get("status") == "scoring_configuration_unavailable":
        return {**out, "status": "unusable", "reason": "vital_score_unavailable"}
    if program_mode == "approved" and score.get("mode") != "approved":
        return {**out, "status": "unusable", "reason": "vital_score_not_approved"}
    if score.get("status") != "calculated" or score.get("overall_score") is None:
        return {**out, "status": "unusable", "reason": "vital_score_insufficient"}
    return {**out, "value": _d(score["overall_score"])}


class _ProgramEval(risk_engine._Eval):
    """The PR 6 evaluator plus risk_flag and vital_score leaves."""

    def __init__(self, specs, resolved, observations, as_of, tv, risk_res, score_res):
        super().__init__(specs, resolved, observations, as_of, tv)
        self.risk_res, self.score_res = risk_res, score_res

    def node(self, n: dict) -> dict:
        if n.get("risk_flag") is not None:
            ref = n["risk_flag"]["ref"]
            r = self.risk_res[ref]
            out = {"type": "risk_flag", "ref": ref, "rule_id": r["rule_id"], "result": None, "reason": None}
            if r["status"] != "usable":
                self.unknown_refs.add(ref)
                return {**out, "reason": r["reason"],
                        "description": f"Risk rule {r['rule_id']}: not evaluated "
                                       f"({REASONS[r['reason']].rstrip('.').lower()})"}
            res = r["risk_state"] == risk_engine.MATCHED
            return {**out, "result": res, "observed": r["risk_state"],
                    "description": f"Risk rule {r['rule_id']} v{r['rule_version']} is "
                                   f"{r['risk_state'].replace('_', ' ')}: {'yes' if res else 'no'}"}
        if n.get("vital_score") is not None:
            leaf, r = n["vital_score"], self.score_res
            out = {"type": "vital_score", "result": None, "reason": None}
            if r["status"] != "usable":
                self.unknown_refs.add("vital_score")
                return {**out, "reason": r["reason"],
                        "description": f"Vital Score: not evaluated ({REASONS[r['reason']].rstrip('.').lower()})"}
            res = risk_engine._cmp(r["value"], leaf["op"], _d(leaf["value"]))
            return {**out, "result": res, "observed": str(r["value"]),
                    "description": f"Vital Score {r['value']} {risk_engine._OP_TEXT[leaf['op']]} {leaf['value']}: "
                                   f"{'yes' if res else 'no'}"}
        return super().node(n)


def evaluate_program(program: dict, observations: list[dict], risk: dict, vital_score: dict | None,
                     population: dict, as_of: date, terminology_verified: bool = False,
                     interests: list[str] | tuple[str, ...] = ()) -> dict:
    with localcontext() as ctx:
        ctx.prec = 28
        return _evaluate(program, observations, risk, vital_score, population, as_of, terminology_verified,
                         interests)


def interest_match(conf: dict, interests) -> dict:
    """The user's explicitly stated topics this program covers. Never part of eligibility."""
    topics = sorted(set(conf.get("interest_topics", [])) & set(interests or ()))
    return {"stated_topics_matched": topics, "matches_stated_interest": bool(topics),
            "note": "Matches a topic you chose. This is about your interest, not your eligibility." if topics else None}


def _base(program: dict, as_of: date, interests) -> dict:
    conf = program["config"]
    return {
        "program_id": program["program_id"], "version": program["version"], "checksum": program["checksum"],
        "mode": program["mode"], "category": conf["category"], "name": conf["name"],
        "engine_version": ENGINE_VERSION, "as_of": as_of.isoformat(), "state": None, "state_reason": None,
        "personalized": False, "criteria": None, "exclusions": None, "matched_conditions": [],
        "matched_exclusions": [], "supporting_observations": [], "risk_evidence": [], "vital_score_evidence": None,
        "missing_information": [], "clinical_references": conf["clinical_references"],
        "population": conf["population"]["description"],
        "limitations": list(LIMITATIONS) + list(conf["limitations"]), "follow_up_guidance": [], "note": None,
        "interest": interest_match(conf, interests),
        "approver_name": program.get("approver_name"), "approval_date": program.get("approval_date"),
    }


def _evaluate(program, observations, risk, vital_score, population, as_of, tv, interests) -> dict:
    conf = program["config"]
    base = _base(program, as_of, interests)
    elig = conf.get("eligibility")
    if elig is None:
        return {**base, "state": UNAVAILABLE, "state_reason": "no_eligibility_criteria", "note": UNAVAILABLE_NOTE}
    pop = _population_check(conf["population"], population)
    if pop == "rule_population_not_applicable":
        return {**base, "personalized": True, "state": NOT_APPLICABLE, "state_reason": "population_not_applicable",
                "note": NOT_APPLICABLE_NOTE}
    if pop == "rule_population_unknown":
        return {**base, "personalized": True, "state": INSUFFICIENT, "state_reason": "population_fact_unknown",
                "note": INSUFFICIENT_NOTE,
                "missing_information": [{"ref": None, "label": "Profile facts", "required": True,
                                         "reason": "population_fact_unknown",
                                         "explanation": REASONS["population_fact_unknown"]}]}
    specs = {o["ref"]: o for o in elig["observations"]}
    resolved = {ref: resolve(spec, observations, as_of, tv) for ref, spec in specs.items()}
    risk_res = {r["ref"]: _resolve_risk(r, risk, program["mode"]) for r in elig["risk_rules"]}
    score_res = _resolve_score(elig.get("vital_score"), vital_score, program["mode"])
    ev = _ProgramEval(specs, resolved, observations, as_of, tv, risk_res, score_res)
    crit = ev.node(elig["criteria"])
    excl = ev.node(elig["exclusions"]) if elig.get("exclusions") else None
    gaps = [ref for ref, r in resolved.items() if r["required"] and (r["status"] != "usable" or ref in ev.unknown_refs)]
    gaps += [ref for ref, r in risk_res.items() if r["required"] and r["status"] != "usable"]
    if score_res and score_res["required"] and score_res["status"] != "usable":
        gaps.append("vital_score")
    if elig["missing_data"]["policy"] == "required_present" and gaps:
        state, reason = INSUFFICIENT, "required_evidence_unusable"
    elif crit["result"] is False:
        state, reason = NOT_ELIGIBLE, "criteria_not_met"
    elif crit["result"] is None:
        state, reason = INSUFFICIENT, "criteria_undetermined"
    elif excl is not None and excl["result"] is True:
        state, reason = NOT_ELIGIBLE, "exclusion_applies"
    elif excl is not None and excl["result"] is None:
        state, reason = INSUFFICIENT, "exclusions_undetermined"
    else:
        state, reason = ELIGIBLE, None

    support = []
    for ref, r in resolved.items():
        sel = r["selected"]
        if sel is None:
            continue
        support.append({"ref": ref, "test_id": r["test_id"], "label": _label(r["test_id"]),
                        "observation_id": sel.get("observation_id"), "report_id": sel.get("report_id"),
                        "value_as_reported": sel.get("value"), "comparator": sel.get("comparator"),
                        "unit_as_reported": sel.get("unit"), "sample_date": sel.get("sample_date"),
                        "usable": r["status"] == "usable"})
    missing = []
    for ref, r in resolved.items():
        why = r["reason"] if r["status"] != "usable" else (r.get("value_reason") if ref in ev.unknown_refs else None)
        if why is None and ref in ev.unknown_refs:
            why = "insufficient_history"
        if why:
            missing.append({"ref": ref, "label": _label(r["test_id"]), "required": r["required"], "reason": why,
                            "explanation": REASONS[why]})
    for ref, r in risk_res.items():
        if r["status"] != "usable":
            missing.append({"ref": ref, "label": f"Risk rule {r['rule_id']}", "required": r["required"],
                            "reason": r["reason"], "explanation": REASONS[r["reason"]]})
    if score_res and score_res["status"] != "usable":
        missing.append({"ref": "vital_score", "label": "Vital Score", "required": score_res["required"],
                        "reason": score_res["reason"], "explanation": REASONS[score_res["reason"]]})
    risk_evidence = [{"ref": ref, "rule_id": r["rule_id"], "rule_version": r["rule_version"],
                      "rule_checksum": r.get("rule_checksum"), "risk_state": r["risk_state"], "usable":
                      r["status"] == "usable", "risk_evaluation_id": r["evaluation_id"]} for ref, r in risk_res.items()]
    score_evidence = None if score_res is None else {
        "snapshot_id": score_res["snapshot_id"], "mode": score_res["mode"], "usable": score_res["status"] == "usable",
        "value": str(score_res["value"]) if score_res["value"] is not None else None}
    out = {**base, "personalized": True, "state": state, "state_reason": reason, "criteria": crit,
           "exclusions": excl, "supporting_observations": support, "missing_information": missing,
           "risk_evidence": risk_evidence, "vital_score_evidence": score_evidence,
           "matched_conditions": [leaf["description"] for leaf in _leaves(crit) if leaf["result"] is True],
           "matched_exclusions": [leaf["description"] for leaf in _leaves(excl) if leaf["result"] is True]
           if excl else []}
    if state == ELIGIBLE:
        out["follow_up_guidance"] = list(conf.get("follow_up_guidance", []))
    else:
        out["note"] = {NOT_ELIGIBLE: EXCLUDED_NOTE if reason == "exclusion_applies" else NOT_ELIGIBLE_NOTE,
                       INSUFFICIENT: INSUFFICIENT_NOTE}[state]
    return out


# ------------------------------------------------------------------ prioritization
TIE_BREAK_TEXT = ("Programs are ordered only by their position in the approved list. Programs matched by the same "
                  "entry (a category) are ordered by program id, then version.")


def prioritize(policy: dict | None, results: list[dict]) -> dict:
    """Select at most ONE primary program among ELIGIBLE results, by an approved explicit order."""
    eligible = sorted((r for r in results if r["state"] == ELIGIBLE), key=lambda r: (r["program_id"], r["version"]))
    ids = [r["program_id"] for r in eligible]
    if policy is None:
        return {"status": "no_approved_policy", "policy": None, "primary": None, "eligible_programs": ids,
                "ranked": False,
                "explanation": "No approved prioritization policy exists, so no program is marked as primary. "
                               "Eligible programs are listed alphabetically, not ranked."}
    conf = policy["config"]
    meta = {"policy_id": policy["policy_id"], "version": policy["version"], "checksum": policy["checksum"],
            "mode": policy["mode"], "title": conf["title"], "rationale": conf["rationale"],
            "tie_break": conf["tie_break"], "tie_break_text": TIE_BREAK_TEXT,
            "approver_name": policy.get("approver_name"), "approval_date": policy.get("approval_date")}
    if not eligible:
        return {"status": "no_eligible_programs", "policy": meta, "primary": None, "eligible_programs": [],
                "ranked": False, "explanation": "You are not currently eligible for any program, so none is primary."}
    candidates = []
    for r in eligible:
        for pos, e in enumerate(conf["order"]):
            if e.get("program_id") == r["program_id"] or (e.get("program_id") is None and
                                                           e.get("category") == r["category"]):
                candidates.append((pos, r["program_id"], r["version"], e))
                break
    if not candidates:
        return {"status": "no_eligible_program_in_policy", "policy": meta, "primary": None, "eligible_programs": ids,
                "ranked": False, "explanation": "None of your eligible programs is listed in the approved "
                                                "prioritization policy, so none is marked as primary."}
    pos, pid, ver, entry = min(candidates, key=lambda c: (c[0], c[1], c[2]))
    return {"status": "primary_selected", "policy": meta, "ranked": False,
            "primary": {"program_id": pid, "version": ver, "policy_position": pos + 1,
                        "matched_entry": {k: v for k, v in entry.items() if v is not None}},
            "eligible_programs": ids,
            "explanation": f"{pid} is listed earliest (position {pos + 1}) in the approved prioritization policy "
                           f"among programs you are eligible for. Other eligible programs are not ranked."}
