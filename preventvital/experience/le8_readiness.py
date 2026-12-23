"""Life's Essential 8 input readiness (Phase 22, UX-08). Which inputs exist; no points, no total, no category.

LE8 is not approved here (registry entry le8_2022), so this module never imports the scoring functions. Inputs that
PreventVital does not collect are named with the reason. No replacement questionnaire is offered.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from ..core.db import utcnow

VERSION = "le8-readiness-1.0.0"
NOTICE = ("This lists which inputs are recorded. It is not a score. The method has not been approved by a clinician for "
          "use here, so no points or total are calculated.")
NOT_COLLECTED = {
    "diet_questionnaire": (
        "Diet questionnaire used by the method (MEPA)",
        "Not collected. The questionnaire was made for eating patterns in the United States, has not been adapted or "
        "tested for Indian diets, and permission to reproduce it has not been confirmed. Your own diet notes are not "
        "used in its place."),
    "household_smoke": ("Living with someone who smokes indoors", "Not collected yet."),
    "lipid_treatment": ("Whether you take cholesterol medicine", "Not recorded as an input and never guessed from a "
                                                                 "medicine list."),
    "bp_treatment": ("Whether you take blood pressure medicine", "Not recorded as an input and never guessed from a "
                                                                 "medicine list."),
}


def _item(key: str, label: str, d: dict) -> dict:
    return {"key": key, "label": label, "status": d.get("status", "missing"),
            "date": d.get("measured_at") or d.get("recorded_for"), "reasons": d.get("reasons") or []}


def _nc(key: str) -> dict:
    label, why = NOT_COLLECTED[key]
    return {"key": key, "label": label, "status": "not_collected", "date": None, "reasons": [], "explanation": why}


def readiness(s: Session, user_id: str) -> dict:
    from ..cardio import assessment, registry
    from ..health import integration as hi
    from ..health import service as hsvc
    now = utcnow()
    inp = assessment.collect_inputs(s, user_id)
    tracking = hi._consented(s, user_id, hsvc.TRACKING)

    def life(domain, key, unit=None):
        return hi._lifestyle(s, user_id, domain, key, unit, now) if tracking else {"status": "no_consent"}

    def lab(test_id, unit):
        labs_ok = inp["hdl_mg_dl"]["status"] != "no_consent"
        return assessment._lab(s, user_id, test_id, unit) if labs_ok else {"status": "no_consent"}

    metrics = [
        ("diet", "Diet", [_nc("diet_questionnaire")]),
        ("physical_activity", "Physical activity", [
            _item("moderate_minutes", "Moderate activity, minutes a week", life("physical_activity",
                                                                                 "moderate_minutes_per_week")),
            _item("vigorous_minutes", "Vigorous activity, minutes a week", life("physical_activity",
                                                                                 "vigorous_minutes_per_week"))]),
        ("nicotine", "Tobacco and nicotine", [_item("tobacco_status", "Smoking status", life("tobacco", "status")),
                                              _nc("household_smoke")]),
        ("sleep", "Sleep", [_item("sleep_hours", "Hours of sleep a night", life("sleep", "duration_hours"))]),
        ("bmi", "Body mass index", [_item("bmi", "Height and weight", inp["bmi"])]),
        ("blood_lipids", "Blood fats", [
            _item("cholesterol_total", "Total cholesterol (mg/dL)", inp["total_cholesterol_mg_dl"]),
            _item("hdl", "HDL cholesterol (mg/dL)", inp["hdl_mg_dl"]), _nc("lipid_treatment")]),
        ("blood_glucose", "Blood sugar", [
            _item("diabetes", "Answer to the diabetes question", inp["diabetes"]),
            _item("hba1c", "HbA1c (%)", lab("hba1c", "%")),
            _item("glucose_fasting", "Fasting glucose (mg/dL)", lab("glucose_fasting", "mg/dL"))]),
        ("blood_pressure", "Blood pressure", [_item("bp", "Blood pressure reading", inp["sbp_mmhg"]),
                                              _nc("bp_treatment")]),
    ]
    out = []
    for mid, label, items in metrics:
        have = sum(i["status"] == "available" for i in items)
        # The source accepts either HbA1c or fasting glucose, so one of the two is enough for that metric.
        need = 2 if mid == "blood_glucose" else len(items)
        status = "recorded" if have >= need else "partly_recorded" if have else (
            "not_collected" if all(i["status"] == "not_collected" for i in items) else "missing")
        out.append({"metric": mid, "label": label, "status": status, "inputs": items})
    reg = registry.models()["le8_2022"]
    return {"version": VERSION, "status": "unapproved_methodology", "name": reg["name"], "notice": NOTICE,
            "metrics": out, "recorded": sum(m["status"] == "recorded" for m in out), "metric_count": len(out),
            "indian_applicability": reg["indian_applicability"], "limitations": reg["limitations"],
            "blocked_by": ["No clinician has approved the method for use in PreventVital.",
                           "The diet questionnaire is not validated for Indian diets and its reuse permission is not "
                           "confirmed.", "Treatment questions and household smoke are not collected."]}
