"""
Clinical integration interface for personal health data (PR 9).

The ONLY read path through which a scoring, risk, program or assistant component may use the new measurements.

    engine_inputs(s, user_id, ConsumerContext(...), requested_ids, production=..., as_of=...)

Rules enforced here:
* The consumer must name a configuration that is clinically approved (`mode="approved"`). A synthetic demonstration
  configuration (`mode="demonstration"`) is accepted only outside production. Anything else gets no data.
* Consent is checked per input group (vital signs/lifestyle: `health_tracking`; history: `medical_history_storage`;
  the assistant additionally needs `personalized_ai`). Inputs without consent are reported as `no_consent`.
* Only current (not superseded), user-confirmed measurements at or before `as_of` are returned.
* Missing information is reported as `missing` (or `no_consent`, `pending_confirmation_only`). It is NEVER replaced by
  a default, a normal value or a population value. A "none to report" history answer is returned as
  `reported_absent`, labelled user-reported, and is not the same as a verified absence.
* Every value carries its provenance (source kind, method, whether independently verified).
* This module computes nothing clinical. It does not implement any cardiovascular risk calculator.

No existing engine calls this module yet: the shipped Vital Score, Health Risk and program configurations are defined
on laboratory tests only, and adding vital-sign parameters to them needs a configuration-schema change plus clinical
approval [CLINICAL]. The WHO readiness view below only reports which inputs exist.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..consent import service as consent
from ..core import audit
from ..core.db import utcnow
from ..core.errors import ApiError
from . import service as svc
from .models import HealthCalculation, HealthFamilyHistory, HealthHistoryEntry, HealthLifestyleRecord

INTERFACE_VERSION = "health-inputs-1.0.0"
CONSUMERS = ("vital_score", "health_risk", "preventive_programs", "vita", "who_cvd_south_asia")

# input id -> (group, kind/domain/category, component/field, unit)
INPUTS: dict[str, tuple[str, str, str | None, str | None]] = {
    "vital.systolic_bp": ("vital", "blood_pressure", "systolic", "mmHg"),
    "vital.diastolic_bp": ("vital", "blood_pressure", "diastolic", "mmHg"),
    "vital.resting_heart_rate": ("vital", "heart_rate", "value", "/min"),
    "vital.respiratory_rate": ("vital", "respiratory_rate", "value", "/min"),
    "vital.oxygen_saturation": ("vital", "oxygen_saturation", "value", "%"),
    "vital.body_temperature": ("vital", "body_temperature", "value", "Cel"),
    "vital.height": ("vital", "height", "value", "cm"),
    "vital.weight": ("vital", "weight", "value", "kg"),
    "vital.waist_circumference": ("vital", "waist_circumference", "value", "cm"),
    "derived.bmi": ("derived", "bmi", None, "kg/m2"),
    "lifestyle.tobacco_status": ("lifestyle", "tobacco", "status", None),
    "lifestyle.smokeless_tobacco_status": ("lifestyle", "smokeless_tobacco", "status", None),
    "lifestyle.alcohol_status": ("lifestyle", "alcohol", "status", None),
    "lifestyle.moderate_minutes_per_week": ("lifestyle", "physical_activity", "moderate_minutes_per_week", "min/wk"),
    "lifestyle.sleep_duration_hours": ("lifestyle", "sleep", "duration_hours", "h"),
    "history.diabetes": ("history", "diabetes", None, None),
    "history.hypertension": ("history", "hypertension", None, None),
    "history.cardiovascular": ("history", "cardiovascular", None, None),
    "history.cardiac_event": ("history", "cardiac_event", None, None),
    "family.premature_cvd_answer": ("family", "premature_cvd_answer", None, None),
}
_PURPOSE = {"vital": svc.TRACKING, "derived": svc.TRACKING, "lifestyle": svc.TRACKING, "history": svc.HISTORY,
            "family": svc.HISTORY}


@dataclass(frozen=True)
class ConsumerContext:
    consumer: str                 # one of CONSUMERS
    mode: str                     # "approved" | "demonstration" (as returned by the governance registries)
    configuration_id: str | None  # the approved configuration that asks for the inputs
    configuration_version: int | None = None


def refusal(ctx: ConsumerContext, production: bool) -> str | None:
    if ctx.consumer not in CONSUMERS:
        return "unknown_consumer"
    if ctx.mode == "approved" and ctx.configuration_id:
        return None
    if ctx.mode == "demonstration" and ctx.configuration_id and not production:
        return None
    if ctx.mode == "demonstration" and production:
        return "demonstration_configuration_refused_in_production"
    return "no_approved_configuration"


def _consented(s: Session, user_id: str, purpose: str) -> bool:
    return all(consent.has_consent(s, user_id, p) for p in svc.REQUIRED[purpose])


def _vital(s, user_id, kind, comp, unit, as_of) -> dict:
    rows = [o for o in svc.list_observations(s, user_id, kind=kind, limit=5000) if o.measured_at <= as_of]
    confirmed = [o for o in rows if o.confirmation == "user_confirmed"]
    if not confirmed:
        return {"status": "pending_confirmation_only" if rows else "missing"}
    o = max(confirmed, key=lambda r: (r.measured_at, r.id))
    c = o.record["components"][comp]
    return {"status": "available", "value": c["value"], "unit": c["unit"], "measured_at": o.measured_at.isoformat(),
            "observation_id": o.id, "source_kind": o.source_kind, "method": o.record.get("method"),
            "context": o.record.get("context"), "independently_verified": o.source_kind == "clinician_recorded"}


def _bmi(s, user_id, as_of) -> dict:
    rows = [c for c in s.scalars(select(HealthCalculation).where(HealthCalculation.user_id == user_id,
                                                                 HealthCalculation.kind == "bmi"))
            if datetime.fromisoformat(c.record["inputs"][0]["measured_at"]) <= as_of]
    if not rows:
        return {"status": "missing"}
    c = max(rows, key=lambda r: (r.record["inputs"][0]["measured_at"], r.id))
    return {"status": "available", "value": c.record["value"], "unit": c.record["unit"],
            "measured_at": c.record["inputs"][0]["measured_at"], "formula_version": c.formula_version,
            "inputs": c.record["inputs"], "independently_verified": False}


def _lifestyle(s, user_id, domain, field, unit, as_of) -> dict:
    rows = s.scalars(select(HealthLifestyleRecord).where(HealthLifestyleRecord.user_id == user_id,
                                                         HealthLifestyleRecord.domain == domain)
                     .order_by(HealthLifestyleRecord.recorded_for.desc(), HealthLifestyleRecord.created_at.desc()))
    for r in rows:
        if r.recorded_for <= as_of.date() and field in r.record["answers"]:
            val = r.record["answers"][field]
            if val == "prefer_not_to_say":
                return {"status": "declined"}
            return {"status": "available", "value": val, "unit": unit, "recorded_for": r.recorded_for.isoformat(),
                    "source_kind": "self_reported", "independently_verified": False}
    return {"status": "missing"}


def _history(s, user_id, category) -> dict:
    rows = list(s.scalars(select(HealthHistoryEntry).where(HealthHistoryEntry.user_id == user_id,
                                                           HealthHistoryEntry.category == category)))
    if not rows:
        return {"status": "missing"}
    if rows[0].record.get("none_reported"):
        return {"status": "reported_absent", "source_kind": "self_reported", "independently_verified": False}
    return {"status": "reported_present", "entries": [h.record["details"] for h in rows],
            "source_kind": "self_reported", "independently_verified": False}


def _family(s, user_id) -> dict:
    f = s.scalar(select(HealthFamilyHistory).where(HealthFamilyHistory.user_id == user_id,
                                                   HealthFamilyHistory.entry_type == "premature_cvd_answer"))
    if f is None:
        return {"status": "missing"}
    if f.record["answer"] in ("unsure", "prefer_not_to_say"):
        return {"status": "declined" if f.record["answer"] == "prefer_not_to_say" else "unsure"}
    return {"status": "available", "value": f.record["answer"], "question": f.record["question"],
            "source_kind": "self_reported", "independently_verified": False}


def engine_inputs(s: Session, user_id: str, ctx: ConsumerContext, requested: list[str], *, production: bool,
                  as_of: datetime | None = None) -> dict:
    unknown = [r for r in requested if r not in INPUTS]
    if unknown:
        raise ApiError(400, "unknown_inputs", "Unknown health input ids.", fields=sorted(unknown))
    why = refusal(ctx, production)
    if why is None and ctx.consumer == "vita" and not consent.has_consent(s, user_id, "personalized_ai"):
        why = "personalized_ai_consent_missing"
    base = {"interface_version": INTERFACE_VERSION, "consumer": ctx.consumer, "mode": ctx.mode,
            "configuration_id": ctx.configuration_id, "configuration_version": ctx.configuration_version}
    if why:
        audit.record("health.inputs.refused", "denied", actor_user_id=user_id, target_type="health_inputs",
                     details={"scope": ctx.consumer, "reason": why})
        return {**base, "status": "refused", "reason": why, "inputs": {}}
    as_of = as_of or utcnow()
    out = {}
    for rid in requested:
        group, key, field, unit = INPUTS[rid]
        if not _consented(s, user_id, _PURPOSE[group]):
            out[rid] = {"status": "no_consent"}
        elif group == "vital":
            out[rid] = _vital(s, user_id, key, field, unit, as_of)
        elif group == "derived":
            out[rid] = _bmi(s, user_id, as_of)
        elif group == "lifestyle":
            out[rid] = _lifestyle(s, user_id, key, field, unit, as_of)
        elif group == "history":
            out[rid] = _history(s, user_id, key)
        else:
            out[rid] = _family(s, user_id)
    n = sum(1 for x in out.values() if x["status"] in ("available", "reported_present", "reported_absent"))
    audit.record("health.inputs.read", actor_user_id=user_id, target_type="health_inputs",
                 details={"scope": ctx.consumer, "mode": ctx.mode, "count": n})
    return {**base, "status": "ok", "as_of": as_of.isoformat(), "inputs": out,
            "missing_data_rule": "Inputs that are not available are reported as such and must not be replaced by "
                                 "default or normal values."}


# ------------------------------------------------------------------------------- WHO South Asia readiness
WHO_SOURCE = {
    "evidence_id": "pubmed_31488387",
    "title": "World Health Organization cardiovascular disease risk charts: revised models to estimate risk in 21 "
             "global regions (Lancet Global Health, 2019)",
    "lab_based_inputs": "age, smoking status, systolic blood pressure, history of diabetes, total cholesterol",
    "non_lab_inputs": "age, smoking status, systolic blood pressure, BMI",
    "derivation_population": "participants aged 40–80 years without a known baseline history of cardiovascular "
                             "disease; models are sex-specific",
}
WHO_STATUS = ("not_implemented", "No WHO risk calculation is implemented or activated in PreventVital. The regional "
              "model coefficients are not in the repository, the charts' licence was not cleared, and no clinician "
              "has approved the method or the action that would follow from a result [CLINICAL].")


_RECORDED = ("available", "reported_present", "reported_absent")


def who_cvd_readiness(s: Session, user_id: str) -> dict:
    """Which inputs of the two published WHO models the user has recorded. Computes no risk."""
    from ..models import UserProfile  # local import: foundation model
    prof = s.get(UserProfile, user_id)
    hd = (prof.health_data or {}) if prof and consent.has_consent(s, user_id, "health_data_storage") else {}
    now = utcnow()
    tracking, history = _consented(s, user_id, svc.TRACKING), _consented(s, user_id, svc.HISTORY)

    def profile_item(key):
        return {"status": "available", "source_kind": "self_reported"} if hd.get(key) not in (None, "") else {
            "status": "missing"}

    sbp = _vital(s, user_id, "blood_pressure", "systolic", "mmHg", now) if tracking else {"status": "no_consent"}
    bmi = _bmi(s, user_id, now) if tracking else {"status": "no_consent"}
    smoking = _lifestyle(s, user_id, "tobacco", "status", None, now) if tracking else {"status": "no_consent"}
    diabetes = _history(s, user_id, "diabetes") if history else {"status": "no_consent"}
    cvd = _history(s, user_id, "cardiovascular") if history else {"status": "no_consent"}
    events = _history(s, user_id, "cardiac_event") if history else {"status": "no_consent"}
    lab_ok = all(consent.has_consent(s, user_id, p) for p in ("health_data_storage", "lab_report_processing"))
    if lab_ok:
        from ..labs import service as labs
        chol = {"status": "available", "source_kind": "laboratory_report_confirmed_by_user"} if labs.confirmed_history(
            s, user_id, "cholesterol_total") else {"status": "missing"}
    else:
        chol = {"status": "no_consent"}

    def avail(x):
        return {k: x[k] for k in ("status", "source_kind", "measured_at", "recorded_for") if k in x}

    items = {"age": profile_item("age"), "sex": profile_item("sex"), "smoking_status": avail(smoking),
             "systolic_bp": avail(sbp), "diabetes_history": avail(diabetes), "total_cholesterol": chol,
             "bmi": avail(bmi)}
    lab_need, nonlab_need = ("age", "sex", "smoking_status", "systolic_bp", "diabetes_history", "total_cholesterol"), (
        "age", "sex", "smoking_status", "systolic_bp", "bmi")
    notes = ["Smokeless tobacco is recorded separately; the published models use smoking status only.",
             "Self-reported values are not clinically verified."]
    if "reported_present" in (cvd["status"], events["status"]):
        notes.append("You reported heart or blood-vessel disease or a previous heart event. The published models "
                     "were derived in people without known cardiovascular disease. This is a note about the models, "
                     "not an assessment of you.")
    return {
        "model_status": WHO_STATUS[0], "model_status_text": WHO_STATUS[1], "source": WHO_SOURCE,
        "inputs": items,
        "laboratory_model_inputs_recorded": [k for k in lab_need if items[k]["status"] in _RECORDED],
        "laboratory_model_inputs_missing": [k for k in lab_need if items[k]["status"] not in _RECORDED],
        "non_laboratory_model_inputs_recorded": [k for k in nonlab_need if items[k]["status"] in _RECORDED],
        "non_laboratory_model_inputs_missing": [k for k in nonlab_need if items[k]["status"] not in _RECORDED],
        "notes": notes, "risk_estimate": None,
    }
