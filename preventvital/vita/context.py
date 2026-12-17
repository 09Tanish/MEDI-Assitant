"""
The VITA context panel (Phase 10): what VITA could use from the signed-in user's OWN records, and what is missing.

Shown to the user so they can see and control it. Requires the same permission as a personal answer
(`service.personal_permission`). Minimal by design: lab reports are listed by date and number of confirmed results
(values stay on the Lab reports page and in answers the user asks for); history entries are shown as statuses, not
details. Every item carries its source and verification status. Missing items are listed as missing.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from ..consent import service as consent
from ..health import integration as hi
from .service import _kind_label, _permission_text, _reading_item, personal_permission

PANEL_KINDS = ("blood_pressure", "heart_rate", "weight", "height", "waist_circumference", "oxygen_saturation")
HISTORY_IDS = ("history.diabetes", "history.hypertension", "history.cardiovascular", "history.cardiac_event",
               "family.premature_cvd_answer")
LIFESTYLE_IDS = ("lifestyle.tobacco_status", "lifestyle.smokeless_tobacco_status", "lifestyle.alcohol_status",
                 "lifestyle.moderate_minutes_per_week", "lifestyle.sleep_duration_hours")
CONSENTS = ("personalized_ai", "conversation_memory", "health_data_storage", "health_tracking",
            "medical_history_storage", "lab_report_processing")
LABELS = {
    "history.diabetes": "Diabetes", "history.hypertension": "High blood pressure",
    "history.cardiovascular": "Heart or blood-vessel disease", "history.cardiac_event": "Previous heart event",
    "family.premature_cvd_answer": "Early heart disease in the family",
    "lifestyle.tobacco_status": "Smoking", "lifestyle.smokeless_tobacco_status": "Smokeless tobacco",
    "lifestyle.alcohol_status": "Alcohol", "lifestyle.moderate_minutes_per_week": "Physical activity (min/week)",
    "lifestyle.sleep_duration_hours": "Sleep (hours)",
}
STATUS_TEXT = {"reported_present": "Reported by you", "reported_absent": "You reported none",
               "missing": "Not recorded", "no_consent": "Consent not given", "declined": "You preferred not to say",
               "unsure": "You were unsure", "available": "Recorded", "pending_confirmation_only": "Awaiting your "
               "confirmation"}


def panel(s: Session, cfg: dict, user_id: str) -> dict:
    consents = {p: consent.has_consent(s, user_id, p) for p in CONSENTS}
    why = personal_permission(s, cfg, user_id, True)
    if why:
        return {"status": "unavailable", "reason": why, "message": _permission_text(why), "consents": consents}
    vitals, missing = [], []
    for k in PANEL_KINDS:
        ser = hi.own_series(s, user_id, k, limit=1)
        if ser["status"] == "no_consent":
            missing.append({"label": _kind_label(k), "state": "no_consent"})
        elif ser["readings"]:
            vitals.append(_reading_item(k, ser["readings"][0]))
        else:
            missing.append({"label": _kind_label(k), "state": "not_recorded",
                            "pending_confirmation": ser.get("pending_confirmation", 0)})
    labs = hi.own_lab_results(s, user_id, limit=500)
    reports = []
    if labs["status"] == "ok":
        seen: dict[str, dict] = {}
        for r in labs["results"]:
            rep = seen.setdefault(r["report_id"], {"report_id": r["report_id"], "sample_date": r.get("sample_date"),
                                                   "confirmed_results": 0, "source": "Laboratory report",
                                                   "verification_status": r["verification_status"]})
            rep["confirmed_results"] += 1
        reports = list(seen.values())[:5]
        if not reports:
            missing.append({"label": "Lab report", "state": "not_recorded"})
    else:
        missing.append({"label": "Lab reports", "state": "no_consent"})
    own = hi.own_records(s, user_id, list(HISTORY_IDS + LIFESTYLE_IDS))["inputs"]

    def row(i):
        x = own[i]
        return {"id": i, "label": LABELS[i], "state": x["status"], "state_text": STATUS_TEXT.get(x["status"],
                                                                                                 x["status"]),
                "value": x.get("value") if i.startswith("lifestyle.") else None,
                "source": "self_reported" if x["status"] not in ("missing", "no_consent") else None,
                "verification_status": x.get("verification_status", "not_verified")
                if x["status"] not in ("missing", "no_consent") else None}
    history = [row(i) for i in HISTORY_IDS]
    lifestyle = [row(i) for i in LIFESTYLE_IDS]
    missing += [{"label": r["label"], "state": r["state"]} for r in history + lifestyle
                if r["state"] in ("missing", "no_consent")]
    return {"status": "ok", "consents": consents, "vitals": vitals, "lab_reports": reports, "history": history,
            "lifestyle": lifestyle, "missing": missing,
            "notes": ["Self-reported history is not a confirmed diagnosis.",
                      "Missing information is shown as missing and never treated as normal.",
                      "Your conversations and records are never added to the shared medical knowledge index."]}
