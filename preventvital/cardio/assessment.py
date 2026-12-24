"""Per-user cardiovascular model availability (Phase 23, CR-11 and CR-12).

For each registry model this reports ONE availability state, in this precedence:

  model_unavailable         the model cannot be reproduced or legally implemented (blocked source / licence)
  not_a_personal_model      research-only or specialist disease-specific; never applied to a person
  unapproved_methodology    implemented but no clinician-approved, release-gated approval exists
  not_applicable            outside the model's published population (age, existing CVD, ...)
  incomplete_inputs         a required input is not recorded (named; never filled or inferred)
  inputs_not_usable         recorded, but data quality, unit conversion or consent rules exclude it
  estimate_available        only for an approved model with every input usable

and, separately, which inputs are recorded or missing so a person can see what a model would need. No estimate is
calculated for any state except `estimate_available`; today no model is approved, so `estimate` is always null.

Rules: no population average fills a missing value; race/ethnicity is never inferred (PreventVital does not record
it); treatment status is never inferred from a medication list; no confidence interval is produced; values in
units other than the model's own are not converted unless a verified conversion applies (W14).
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from ..consent import service as consent
from ..core.db import utcnow
from . import equations, globorisk, registry, service

ASSESSMENT_VERSION = "cardio-assessment-1.0.0"
STATES = ("model_unavailable", "not_a_personal_model", "unapproved_methodology", "not_applicable",
          "incomplete_inputs", "inputs_not_usable", "estimate_available")
STATE_TEXT = {
    "model_unavailable": "This model cannot be used: its exact published equations or permissions were not available.",
    "not_a_personal_model": "This tool is for research or specialist care and is never applied to an individual here.",
    "unapproved_methodology": "This model has not been reviewed and approved by a clinician for use in PreventVital, "
                              "so no estimate is shown.",
    "not_applicable": "This model was not developed for people with your recorded characteristics.",
    "incomplete_inputs": "Some information this model needs is not recorded.",
    "inputs_not_usable": "Some recorded information cannot be relied on yet (see the data-quality notes).",
    "estimate_available": "An estimate is available from an approved model.",
}
# Model input -> how it is read. Units are each model's own source units.
HISTORY = "cardiovascular_history"   # every risk model excludes people with known CVD: unanswered is missing, not "no"
MODEL_INPUTS = {
    "globorisk_office_india": ("age", "sex", "sbp_mmhg", "bmi", "current_smoker", HISTORY),
    "globorisk_lab_india": ("age", "sex", "sbp_mmhg", "total_cholesterol_mmol_l", "current_smoker", "diabetes",
                            HISTORY),
    "pce_2013": ("age", "sex", "race_group", "total_cholesterol_mg_dl", "hdl_mg_dl", "sbp_mmhg", "bp_treated",
                 "current_smoker", "diabetes", HISTORY),
    "framingham_bmi_2008": ("age", "sex", "bmi", "sbp_mmhg", "bp_treated", "current_smoker", "diabetes",
                            HISTORY),
    "framingham_bmi_2008_india_carrs": ("age", "sex", "bmi", "sbp_mmhg", "bp_treated", "current_smoker", "diabetes",
                            HISTORY),
    "framingham_bmi_2008_india_icmr": ("age", "sex", "bmi", "sbp_mmhg", "bp_treated", "current_smoker", "diabetes",
                            HISTORY),
}
NOT_RECORDED_BY_DESIGN = {
    "race_group": "PreventVital does not record race or ethnicity and never infers it.",
    "bp_treated": "Blood-pressure treatment status is not recorded as a model input and is not inferred from a "
                  "medication list.",
}


def _lab(s: Session, user_id: str, test_id: str, unit: str) -> dict:
    from ..dataquality import readiness
    from ..labs import service as labs
    rows = labs.confirmed_history(s, user_id, test_id)
    if not rows:
        return {"status": "missing"}
    kept, report = readiness.filter_rows(s, user_id, rows, "cardiovascular_model")
    if not kept:
        reasons = sorted({r for x in report["excluded"] for r in x["reasons"]})
        return {"status": "not_usable", "reasons": reasons}
    r = kept[0]  # newest usable confirmed result
    if (r.get("unit") or "") != unit:
        return {"status": "not_usable", "reasons": ["unit_differs_from_model_unit_conversion_not_approved"],
                "unit": r.get("unit")}
    try:
        val = float(r.get("value"))
    except (TypeError, ValueError):
        return {"status": "not_usable", "reasons": ["non_numeric_value"]}
    return {"status": "available", "value": val, "unit": unit, "measured_at": r.get("sample_date"),
            "source_kind": "laboratory_report_confirmed_by_user", "observation_id": r.get("observation_id")}


def _number(item: dict) -> dict:
    """Health records store exact decimal text; the equations need a number. The stored value is not changed."""
    if item.get("status") != "available":
        return item
    try:
        return {**item, "value": float(item["value"])}
    except (TypeError, ValueError):
        return {"status": "not_usable", "reasons": ["non_numeric_value"]}


def collect_inputs(s: Session, user_id: str) -> dict:
    """Every model input the user has recorded, each with status and provenance. Nothing is filled or inferred."""
    from ..health import integration as hi
    from ..health import service as hsvc
    from ..accounts.profile_age import age_input
    from ..core.models import UserProfile
    now = utcnow()
    prof = s.get(UserProfile, user_id)
    hd = (prof.health_data or {}) if prof and consent.has_consent(s, user_id, "health_data_storage") else {}
    tracking = hi._consented(s, user_id, hsvc.TRACKING)
    history = hi._consented(s, user_id, hsvc.HISTORY)
    labs_ok = all(consent.has_consent(s, user_id, p) for p in ("health_data_storage", "lab_report_processing"))
    out: dict[str, dict] = {}

    def prof_item(key):
        v = hd.get(key)
        return {"status": "available", "value": v, "source_kind": "self_reported"} if v not in (None, "") else {
            "status": "missing"}

    out["age"], out["sex"] = age_input(hd), prof_item("sex")
    if out["sex"].get("value") == "prefer_not_to_say":
        out["sex"] = {"status": "declined"}
    elif out["sex"].get("value") not in (None, "male", "female"):   # the published equations have no other category
        out["sex"] = {"status": "not_usable", "reasons": ["no_published_equation_for_recorded_sex"],
                      "source_kind": "self_reported"}
    if tracking:
        out["sbp_mmhg"] = _number(hi._vital(s, user_id, "blood_pressure", "systolic", "mmHg", now))
        out["bmi"] = _number(hi._bmi(s, user_id, now))
        tob = hi._lifestyle(s, user_id, "tobacco", "status", None, now)
        if tob["status"] == "available":
            tob = {**tob, "value": tob["value"] == "current", "recorded_answer": tob["value"]}
        out["current_smoker"] = tob
    else:
        for k in ("sbp_mmhg", "bmi", "current_smoker"):
            out[k] = {"status": "no_consent"}
    if history:
        dm = hi._history(s, user_id, "diabetes")
        out["diabetes"] = ({"status": "available", "value": dm["status"] == "reported_present",
                            "source_kind": "self_reported"} if dm["status"] in ("reported_present", "reported_absent")
                           else dm)
        cvd = [hi._history(s, user_id, c)["status"] for c in ("cardiovascular", "cardiac_event")]
        if "reported_present" in cvd:
            out[HISTORY] = {"status": "available", "value": True, "source_kind": "self_reported"}
        elif all(c == "reported_absent" for c in cvd):
            out[HISTORY] = {"status": "available", "value": False, "source_kind": "self_reported"}
        else:
            out[HISTORY] = {"status": "missing",
                            "note": "Heart history has not been fully answered; it is never assumed to be absent."}
    else:
        out["diabetes"], out[HISTORY] = {"status": "no_consent"}, {"status": "no_consent"}
    if labs_ok:
        out["total_cholesterol_mg_dl"] = _lab(s, user_id, "cholesterol_total", "mg/dL")
        out["total_cholesterol_mmol_l"] = _lab(s, user_id, "cholesterol_total", "mmol/L")
        out["hdl_mg_dl"] = _lab(s, user_id, "hdl_cholesterol", "mg/dL")
    else:
        for k in ("total_cholesterol_mg_dl", "total_cholesterol_mmol_l", "hdl_mg_dl"):
            out[k] = {"status": "no_consent"}
    for k, why in NOT_RECORDED_BY_DESIGN.items():
        out[k] = {"status": "not_recorded_by_design", "note": why}
    for v in out.values():   # recency is reported, never used to exclude: no approved freshness policy (W16)
        ts = v.get("measured_at") or v.get("recorded_for")
        if ts:
            try:
                v["age_days"] = (now.date() - datetime.fromisoformat(str(ts)[:10]).date()).days
            except ValueError:
                pass
    return out


def _applicability(m: dict, inputs: dict) -> list[str]:
    problems = []
    el = m.get("eligibility") or {}
    age = inputs.get("age", {})
    if age.get("status") == "available" and el.get("age_min") is not None:
        try:
            a = float(age["value"])
            if a < el["age_min"] or (el.get("age_max") is not None and a > el["age_max"]):
                problems.append("age_outside_published_range")
        except (TypeError, ValueError):
            problems.append("age_not_numeric")
    if inputs.get(HISTORY, {}).get("value") is True and el.get("exclusions"):
        problems.append("reported_existing_cardiovascular_disease")
    return problems


def _calculate(model_id: str, inputs: dict, sex: str, group: str | None):
    v = {k: inputs[k]["value"] for k in MODEL_INPUTS[model_id] if k in inputs and "value" in inputs[k]}
    if model_id == "pce_2013":
        return equations.pce_2013(group=group, age=v["age"], total_cholesterol_mg_dl=v["total_cholesterol_mg_dl"],
                                  hdl_mg_dl=v["hdl_mg_dl"], sbp_mmhg=v["sbp_mmhg"], bp_treated=v["bp_treated"],
                                  smoker=v["current_smoker"], diabetes=v["diabetes"])
    if model_id.startswith("globorisk_"):
        lab = model_id == "globorisk_lab_india"
        return globorisk.india(version="lab" if lab else "office", sex=sex, age=v["age"], sbp_mmhg=v["sbp_mmhg"],
                               smoker=v["current_smoker"], diabetes=v.get("diabetes"), bmi=v.get("bmi"),
                               total_cholesterol_mmol_l=v.get("total_cholesterol_mmol_l"))
    ref = {"framingham_bmi_2008": "framingham_original", "framingham_bmi_2008_india_carrs": "india_carrs_who2012",
           "framingham_bmi_2008_india_icmr": "india_icmr_who2012"}[model_id]
    return equations.framingham_bmi_2008(sex=sex, age=v["age"], bmi=v["bmi"], sbp_mmhg=v["sbp_mmhg"],
                                         bp_treated=v["bp_treated"], smoker=v["current_smoker"],
                                         diabetes=v["diabetes"], reference_set=ref)


def assess_user(s: Session, cfg: dict, user_id: str) -> dict:
    inputs = collect_inputs(s, user_id)
    approved, refused = service.approved_models(s, cfg)
    results = []
    for mid, m in registry.models().items():
        needed = MODEL_INPUTS.get(mid, ())
        recorded = [k for k in needed if inputs.get(k, {}).get("status") == "available"]
        missing = [k for k in needed if inputs.get(k, {}).get("status") in (None, "missing", "no_consent",
                                                                           "not_recorded_by_design", "declined",
                                                                           "pending_confirmation_only")]
        not_usable = {k: inputs[k].get("reasons") for k in needed if inputs.get(k, {}).get("status") == "not_usable"}
        applicability = _applicability(m, inputs) if needed else []
        if m["implementation_status"] == "blocked_source_unavailable":
            state = "model_unavailable"
        elif m["category"] in ("research_only", "specialist_disease_specific"):
            state = "not_a_personal_model"
        elif m["category"] == "health_construct":
            # A health construct (LE8) would reach users only as a Vital Score methodology, through the Vital Score's
            # own formula governance; it is never scored here.
            state = "unapproved_methodology"
        elif mid not in approved:
            state = "unapproved_methodology"
        elif applicability:
            state = "not_applicable"
        elif missing:
            state = "incomplete_inputs"
        elif not_usable:
            state = "inputs_not_usable"
        else:
            state = "estimate_available"
        estimate = None
        if state == "estimate_available":
            try:
                r = _calculate(mid, inputs, str(inputs["sex"]["value"]), inputs.get("race_group", {}).get("value"))
                estimate = {"risk_percent_1dp": r.risk_percent_1dp, "horizon_years": m["horizon_years"],
                            "outcome": m["predicted_outcome"], "model_version": m["version"],
                            "coefficients_sha256": r.coefficients_sha256,
                            "approval_id": approved[mid].record_id, "confidence_interval": None,
                            "confidence_interval_note": "The published model gives a point estimate only."}
            except equations.NotApplicable as exc:
                state = "not_applicable"
                applicability = applicability + [f"calculation_refused: {exc}"]
            except equations.InvalidInput as exc:
                state = "inputs_not_usable"
                not_usable = {**not_usable, "calculation": [str(exc)]}
        results.append({"model_id": mid, "name": m["name"], "category": m["category"], "state": state,
                        "state_text": STATE_TEXT[state], "inputs_required": list(needed),
                        "inputs_recorded": recorded, "inputs_missing": missing, "inputs_not_usable": not_usable,
                        "applicability_problems": applicability, "estimate": estimate,
                        "indian_applicability": m["indian_applicability"], "limitations": m["limitations"]})
    return {"assessment_version": ASSESSMENT_VERSION, "registry_version": registry.load()["registry_version"],
            "inputs": {k: _public_input(v) for k, v in inputs.items()},
            "models": results, "approval_refusals": refused,
            "cardiac_arrest_note": "No model here predicts cardiac arrest or when one might happen. Cardiac arrest is "
                                   "an emergency: call 112 and start CPR.",
            "notes": ["Self-reported values are not clinically verified.",
                      "Recency is shown for information only; no approved freshness rule excludes older values."]}


def _public_input(v: dict) -> dict:
    keep = ("status", "source_kind", "measured_at", "recorded_for", "age_days", "unit", "reasons", "note")
    return {k: v[k] for k in keep if k in v}


def availability(s: Session, cfg: dict, user_id: str | None) -> dict:
    """Availability only, for VITA and dashboards: never returns a risk number, so no caller can repeat one."""
    approved, _ = service.approved_models(s, cfg)
    usable = [m for mid, m in registry.models().items() if mid in approved and m["category"] == "risk_prediction"]
    out = {"status": "available" if usable else "not_available", "approved_models": [m["name"] for m in usable],
           "models_compared": len(registry.models()), "reference_model": None, "inputs_missing": []}
    if user_id:
        # The model that needs the fewest measurements shows the user what is not recorded. Not a recommendation.
        a = next(m for m in assess_user(s, cfg, user_id)["models"] if m["model_id"] == "globorisk_office_india")
        out.update(reference_model=a["name"], inputs_missing=a["inputs_missing"],
                   inputs_not_usable=sorted(a["inputs_not_usable"]))
    out["text"] = (
        f"PreventVital has compared {out['models_compared']} published heart-health methods. "
        + ("At least one is approved; any estimate appears only on your health profile page, with its limits. "
           if usable else "None has been approved by a clinician, so no heart-risk estimate is shown. ")
        + "Most were developed outside India, and evidence of how well they work for people in India is limited. "
          "None of them predicts cardiac arrest.")
    return out
