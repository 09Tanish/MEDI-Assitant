"""
Clinical integration interface for personal health data (PR 9; approval verification rewritten in Phase 10).

Two separate read paths, with separate permissions:

1. `engine_inputs(s, cfg, user_id, ClinicalRequest(...), requested_ids)` — for CLINICAL ASSESSMENT (Vital Score,
   health risk, program matching, a future CVD model). The caller only *names* the configuration it runs
   (consumer, configuration id, version, checksum). Nothing it says about approval is trusted. The server
   independently verifies, in order:
     consumer authorisation   the consumer is a registered clinical consumer (VITA is not one)
     implementation           the consumer's capability is implemented
     release gates            `assurance.gates.release_problem` for the consumer's capability (production)
     existence                a stored configuration with that id exists in the consumer's own registry
     approval + integrity     the owning service's active-configuration selector accepts it: approved by someone
                              other than its author, effective and unexpired, checksum and metadata intact (or a
                              synthetic demonstration configuration, and then only outside production)
     version                  the named version is the one currently active (an older approval is stale)
     checksum                 the caller's checksum equals the stored one
     applicability            every requested input is declared by the configuration (`health_inputs`)
     consent                  per input group, as before
   The mode ("approved" / "demonstration") and the production flag are derived on the server, never taken from
   the caller. Today no configuration schema declares `health_inputs`, so every clinical request is refused with
   `inputs_not_declared_by_configuration`: no engine reads vital signs, lifestyle or history yet [CLINICAL].

2. `own_records(...)`, `own_series(...)`, `own_lab_results(...)` — for SHOWING AND EXPLAINING a user's own recorded
   data to that user (VITA). No clinical configuration is needed, because nothing is assessed: values are returned
   exactly as recorded, with provenance, and nothing is classified. Requires the user's own consents for the data
   group plus `personalized_ai`. The user id always comes from the authenticated session of the caller's request.

Rules for both paths:
* Only current (not superseded), user-confirmed measurements at or before `as_of` are returned as values.
* Missing information is reported as `missing` (or `no_consent`, `pending_confirmation_only`). It is NEVER replaced by
  a default, a normal value or a population value. A "none to report" history answer is returned as
  `reported_absent`, labelled user-reported, and is not the same as a verified absence.
* Every value carries its provenance (source kind, method, confirmation and verification status, limitations).
* This module computes nothing clinical. It does not implement any cardiovascular risk calculator.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.environment import is_production
from ..consent import service as consent
from ..core import audit
from ..core.db import utcnow
from ..core.errors import ApiError
from ..dataquality import model
from ..dataquality import service as dq
from . import service as svc
from .models import HealthCalculation, HealthFamilyHistory, HealthHistoryEntry, HealthLifestyleRecord

INTERFACE_VERSION = "health-inputs-2.0.0"
_RECORDED = ("available", "reported_present", "reported_absent")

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

LIMITATIONS = {
    "self_reported": "Entered by you; not checked by a clinician.",
    "device_import": "Imported from a device and confirmed by you; device accuracy is not verified.",
    "history": "Reported by you; this is not a confirmed diagnosis.",
    "derived": "Calculated from your recorded height and weight; it inherits their limitations.",
    "lab": "Copied from your laboratory report and confirmed by you; the laboratory's printed reference range "
           "applies to that laboratory and method only.",
}
DATA_QUALITY_LIMITATION = ("Data quality: this result may duplicate or conflict with another record, or its unit "
                           "cannot be compared with your other results yet. Review it on the Data quality page.")


# ------------------------------------------------------------------------- clinical consumers (server side)
def _score_active(s, cfg):
    from ..score import service as score
    active, _ = score.active_config(s, cfg)
    return [active] if active else []


def _risk_active(s, cfg):
    from ..risk import service as risk
    rules, _, _ = risk.active_rules(s, cfg)
    return rules


def _programs_active(s, cfg):
    from ..programs import service as programs
    rows, _, _ = programs.active_programs(s, cfg)
    return rows


def _registry(consumer):
    if consumer == "vital_score":
        from ..score.service import REGISTRY
    elif consumer == "health_risk":
        from ..risk.service import REGISTRY
    else:
        from ..programs.service import PROGRAMS as REGISTRY
    return REGISTRY


# consumer -> (release-gate capability, resolver of the configurations the owning service would actually run)
CLINICAL_CONSUMERS: dict[str, tuple[str, object]] = {
    "vital_score": ("vital_score", _score_active),
    "health_risk": ("health_risk_rules", _risk_active),
    "preventive_programs": ("preventive_program_matching", _programs_active),
    "who_cvd_south_asia": ("who_cvd_risk_estimate", None),  # not implemented: always refused
}


@dataclass(frozen=True)
class ClinicalRequest:
    """What a clinical engine says about itself. Nothing here is trusted; see `verify_clinical_request`."""
    consumer: str
    configuration_id: str
    configuration_version: int
    configuration_checksum: str


def _key(row) -> str:
    for attr in ("formula_id", "rule_id", "key"):
        if hasattr(row, attr):
            return getattr(row, attr)
    raise AttributeError("active configuration without a key")


def verify_clinical_request(s: Session, cfg: dict, req: ClinicalRequest, requested: list[str]) -> tuple[dict | None,
                                                                                                         str | None]:
    """(verified, None) or (None, refusal code). Read-only; derives everything from server-side state."""
    if not isinstance(req, ClinicalRequest):
        return None, "invalid_request"
    if req.consumer == "vita":
        return None, "assistant_is_not_a_clinical_consumer"
    if req.consumer not in CLINICAL_CONSUMERS:
        return None, "unauthorized_consumer"
    capability, resolver = CLINICAL_CONSUMERS[req.consumer]
    if resolver is None:
        return None, "capability_not_implemented"
    from ..assurance.gates import release_problem
    gate = release_problem(s, cfg, capability)
    if gate:
        return None, f"release_gate:{gate}"
    if not (isinstance(req.configuration_id, str) and req.configuration_id and isinstance(
            req.configuration_version, int) and isinstance(req.configuration_checksum, str)):
        return None, "configuration_not_identified"
    reg = _registry(req.consumer)
    stored = s.scalars(select(reg.model).where(getattr(reg.model, reg.key) == req.configuration_id)).all()
    if not stored:
        return None, "configuration_not_found"
    active = [a for a in resolver(s, cfg) if _key(a) == req.configuration_id]
    if not active:
        return None, "configuration_not_active"  # not approved, retired, expired, tampered or refused here
    current = active[0]
    if current.version != req.configuration_version:
        return None, "stale_configuration_version"
    if current.checksum != req.configuration_checksum:
        return None, "configuration_checksum_mismatch"
    declared = current.config.get("health_inputs") or []
    if not set(requested) <= set(declared):
        return None, "inputs_not_declared_by_configuration"
    return {"consumer": req.consumer, "capability": capability, "configuration_id": req.configuration_id,
            "configuration_version": current.version, "checksum": current.checksum, "mode": current.mode,
            "production": is_production(cfg)}, None


def _consented(s: Session, user_id: str, purpose: str) -> bool:
    return all(consent.has_consent(s, user_id, p) for p in svc.REQUIRED[purpose])


def _obs_view(o, comp: str) -> dict:
    c = o.record["components"][comp]
    src = o.source_kind
    return {"status": "available", "value": c["value"], "unit": c["unit"], "measured_at": o.measured_at.isoformat(),
            "observation_id": o.id, "source_kind": src, "method": o.record.get("method"),
            "context": o.record.get("context"), "confirmation_status": o.confirmation,
            "independently_verified": src == "clinician_recorded",
            "verification_status": "clinician_recorded" if src == "clinician_recorded" else "not_verified",
            "limitations": [LIMITATIONS["device_import" if src == "device_imported" else "self_reported"]]}


def _vital(s, user_id, kind, comp, unit, as_of) -> dict:
    rows = [o for o in svc.list_observations(s, user_id, kind=kind, limit=5000) if o.measured_at <= as_of]
    confirmed = [o for o in rows if o.confirmation == "user_confirmed"]
    if not confirmed:
        return {"status": "pending_confirmation_only" if rows else "missing"}
    return _obs_view(max(confirmed, key=lambda r: (r.measured_at, r.id)), comp)


def _bmi(s, user_id, as_of) -> dict:
    rows = [c for c in s.scalars(select(HealthCalculation).where(HealthCalculation.user_id == user_id,
                                                                 HealthCalculation.kind == "bmi"))
            if datetime.fromisoformat(c.record["inputs"][0]["measured_at"]) <= as_of]
    if not rows:
        return {"status": "missing"}
    c = max(rows, key=lambda r: (r.record["inputs"][0]["measured_at"], r.id))
    return {"status": "available", "value": c.record["value"], "unit": c.record["unit"],
            "measured_at": c.record["inputs"][0]["measured_at"], "formula_version": c.formula_version,
            "inputs": c.record["inputs"], "source_kind": "calculated", "independently_verified": False,
            "verification_status": "not_verified", "limitations": [LIMITATIONS["derived"]]}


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
                    "source_kind": "self_reported", "independently_verified": False,
                    "verification_status": "not_verified", "limitations": [LIMITATIONS["self_reported"]]}
    return {"status": "missing"}


def _history(s, user_id, category) -> dict:
    rows = list(s.scalars(select(HealthHistoryEntry).where(HealthHistoryEntry.user_id == user_id,
                                                           HealthHistoryEntry.category == category)))
    if not rows:
        return {"status": "missing"}
    if rows[0].record.get("none_reported"):
        return {"status": "reported_absent", "source_kind": "self_reported", "independently_verified": False}
    return {"status": "reported_present", "entries": [h.record["details"] for h in rows],
            "source_kind": "self_reported", "independently_verified": False,
            "verification_status": "user_reported_not_a_confirmed_diagnosis", "limitations": [LIMITATIONS["history"]]}


def _family(s, user_id) -> dict:
    f = s.scalar(select(HealthFamilyHistory).where(HealthFamilyHistory.user_id == user_id,
                                                   HealthFamilyHistory.entry_type == "premature_cvd_answer"))
    if f is None:
        return {"status": "missing"}
    if f.record["answer"] in ("unsure", "prefer_not_to_say"):
        return {"status": "declined" if f.record["answer"] == "prefer_not_to_say" else "unsure"}
    return {"status": "available", "value": f.record["answer"], "question": f.record["question"],
            "source_kind": "self_reported", "independently_verified": False,
            "verification_status": "user_reported_not_a_confirmed_diagnosis", "limitations": [LIMITATIONS["history"]]}


def _read(s, user_id, requested, as_of) -> dict:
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
    return out


def _check_ids(requested: list[str]) -> None:
    unknown = [r for r in requested if r not in INPUTS]
    if unknown:
        raise ApiError(400, "unknown_inputs", "Unknown health input ids.", fields=sorted(unknown))


MISSING_RULE = ("Inputs that are not available are reported as such and must not be replaced by default or normal "
                "values.")


def engine_inputs(s: Session, cfg: dict, user_id: str, req: ClinicalRequest, requested: list[str], *,
                  as_of: datetime | None = None) -> dict:
    """Inputs for a clinical engine, after server-side verification of its configuration (see module docstring)."""
    _check_ids(requested)
    verified, why = verify_clinical_request(s, cfg, req, requested)
    base = {"interface_version": INTERFACE_VERSION, "consumer": getattr(req, "consumer", None),
            "configuration_id": getattr(req, "configuration_id", None)}
    if why:
        audit.record("health.inputs.refused", "denied", actor_user_id=user_id, target_type="health_inputs",
                     details={"scope": str(base["consumer"])[:40], "reason": why})
        return {**base, "status": "refused", "reason": why, "inputs": {}}
    as_of = as_of or utcnow()
    out = _read(s, user_id, requested, as_of)
    n = sum(1 for x in out.values() if x["status"] in _RECORDED)
    audit.record("health.inputs.read", actor_user_id=user_id, target_type="health_inputs",
                 details={"scope": req.consumer, "mode": verified["mode"], "count": n})
    return {**base, "status": "ok", "verified": verified, "mode": verified["mode"], "as_of": as_of.isoformat(),
            "inputs": out, "missing_data_rule": MISSING_RULE}


# ------------------------------------------------------------------ own records (display and explanation only)
def own_records_refusal(s: Session, user_id: str) -> str | None:
    return None if consent.has_consent(s, user_id, "personalized_ai") else "personalized_ai_consent_missing"


def own_records(s: Session, user_id: str, requested: list[str], *, as_of: datetime | None = None) -> dict:
    """The user's own recorded values for display/explanation to that user. Assesses nothing."""
    _check_ids(requested)
    why = own_records_refusal(s, user_id)
    if why:
        return {"interface_version": INTERFACE_VERSION, "purpose": "own_records", "status": "refused",
                "reason": why, "inputs": {}}
    as_of = as_of or utcnow()
    out = _read(s, user_id, requested, as_of)
    audit.record("health.own_records.read", actor_user_id=user_id, target_type="health_inputs",
                 details={"scope": "vita", "count": sum(1 for x in out.values() if x["status"] in _RECORDED)})
    return {"interface_version": INTERFACE_VERSION, "purpose": "own_records", "status": "ok",
            "as_of": as_of.isoformat(), "inputs": out, "missing_data_rule": MISSING_RULE}


SERIES_KINDS = {"blood_pressure": ("systolic", "diastolic"), "heart_rate": ("value",), "weight": ("value",),
                "oxygen_saturation": ("value",), "body_temperature": ("value",), "respiratory_rate": ("value",),
                "waist_circumference": ("value",), "height": ("value",)}


def own_series(s: Session, user_id: str, kind: str, *, limit: int = 20) -> dict:
    """Confirmed readings of one kind, newest first, exactly as recorded (no classification)."""
    if kind not in SERIES_KINDS:
        raise ApiError(400, "invalid_field", "Unknown measurement kind.", fields=["kind"])
    if own_records_refusal(s, user_id):
        return {"status": "refused", "reason": "personalized_ai_consent_missing", "readings": []}
    if not _consented(s, user_id, svc.TRACKING):
        return {"status": "no_consent", "readings": []}
    rows = [o for o in svc.list_observations(s, user_id, kind=kind, limit=500) if o.confirmation == "user_confirmed"]
    pending = sum(1 for o in svc.list_observations(s, user_id, kind=kind, limit=500)
                  if o.confirmation != "user_confirmed")
    readings = []
    for o in rows[:limit]:
        comps = {c: _obs_view(o, c) for c in SERIES_KINDS[kind] if c in o.record["components"]}
        readings.append({"observation_id": o.id, "measured_at": o.measured_at.isoformat(),
                         "source_kind": o.source_kind, "method": o.record.get("method"),
                         "context": o.record.get("context"), "values": {
                             c: {"value": v["value"], "unit": v["unit"]} for c, v in comps.items()},
                         "verification_status": "clinician_recorded" if o.source_kind == "clinician_recorded"
                         else "not_verified"})
    audit.record("health.own_records.read", actor_user_id=user_id, target_type="health_inputs",
                 details={"scope": "vita", "count": len(readings)})
    return {"status": "ok", "kind": kind, "readings": readings, "total_confirmed": len(rows),
            "pending_confirmation": pending}


def own_lab_results(s: Session, user_id: str, *, test_id: str | None = None, limit: int = 60) -> dict:
    """The user's confirmed laboratory results (newest sample first), values exactly as confirmed. Requires the
    lab consents plus `personalized_ai`. The printed reference range and flag are the laboratory's own text."""
    if own_records_refusal(s, user_id):
        return {"status": "refused", "reason": "personalized_ai_consent_missing", "results": []}
    if not all(consent.has_consent(s, user_id, p) for p in ("health_data_storage", "lab_report_processing")):
        return {"status": "no_consent", "results": []}
    from ..labs import service as labs
    rows = labs.confirmed_history(s, user_id, test_id)[:limit]
    results = [{"observation_id": r["observation_id"], "report_id": r["report_id"], "test_id": r.get("test_id"),
                "test_name": r.get("test_name"), "value": r.get("value"), "comparator": r.get("comparator"),
                "unit": r.get("unit"), "reference_range_text": r.get("reference_range_text"),
                "printed_flag": r.get("printed_flag"), "printed_flag_text": r.get("printed_flag_text"),
                "sample_date": r.get("sample_date"),
                "source_kind": "laboratory_report", "confirmation_status": "user_confirmed",
                "verification_status": "typed_from_report_by_user" if r.get("typed_by_user") else
                "copied_from_report_confirmed_by_user", "limitations": [LIMITATIONS["lab"]]}
               for r in rows]
    # Phase 20 (DQ-13, vita_context): annotate, never hide. A possible duplicate, a conflicting record or a unit
    # whose conversion is unverified is shown with a limitation, so VITA cannot present it as settled.
    from ..dataquality import readiness
    notes = readiness.annotate(s, user_id, rows)
    for res in results:
        dq = notes.get(res["observation_id"]) or {"status": "no_issue_detected", "reasons": []}
        res["data_quality_status"] = dq["status"]
        if dq["reasons"]:
            res["limitations"] = res["limitations"] + [DATA_QUALITY_LIMITATION]
    audit.record("health.own_records.read", actor_user_id=user_id, target_type="lab_results",
                 details={"scope": "vita", "count": len(results)})
    return {"status": "ok", "results": results}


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


def who_cvd_readiness(s: Session, user_id: str) -> dict:
    """Which inputs of the two published WHO models the user has recorded. Computes no risk."""
    from ..core.models import UserProfile  # local import: foundation model
    from ..accounts.profile_age import age_input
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
        return {k: x[k] for k in ("status", "source_kind", "measured_at", "recorded_for", "reasons", "note") if k in x}

    items = {"age": avail(age_input(hd)), "sex": profile_item("sex"), "smoking_status": avail(smoking),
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


# ------------------------------------------------------------------------------- data quality summary
@dq.on_vitals_summary
def vitals_quality(s: Session, user_id: str) -> dict:
    """The part of the data quality summary that describes vital signs."""
    if not (consent.has_consent(s, user_id, "health_data_storage")
            and consent.has_consent(s, user_id, svc.TRACKING)):
        return {"status": "not_authorized", "missing": model.MISSING_TEXT["not_authorized"]}
    views = [v for o in svc.list_observations(s, user_id, limit=5000) for v in model.health_view(o)]
    by_source: dict[str, int] = {}
    for v in views:
        by_source[v["provenance"]["primary"]] = by_source.get(v["provenance"]["primary"], 0) + 1
    return {"status": "ok", "total": len(views),
            "confirmed": sum(v["confirmation"] == "confirmed" for v in views),
            "unconfirmed": sum(v["confirmation"] != "confirmed" for v in views),
            "unconfirmed_device_readings": sum(v["confirmation"] != "confirmed"
                                               and v["provenance"]["primary"] == model.DEVICE_IMPORTED for v in views),
            "by_provenance": dict(sorted(by_source.items())),
            "validation": dq.count_values(v["validation"]["status"] for v in views)}
