"""Normalized observation representation and the pure data-quality classifiers (DQ-01, 02, 05, 08, 10, 12).

Everything here is deterministic and side-effect free. It READS the layers the lab and health modules already
keep (raw, normalized, user corrections, confirmed snapshot, amendments) and never writes them, so original
values cannot be overwritten from here.

Data quality is not medical health: no function here says whether a value is good, bad, normal or abnormal.
There are no clinical limits. A value is never rejected for being clinically unusual.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

from ..labs.numbers import NumberError, parse_number
from ..measures import units as U

MODEL_VERSION = "dq-model-1.0.0"

# ------------------------------------------------------------------------------------------- DQ-01 statuses
VALID, INVALID_FORMAT, INCOMPLETE, UNSUPPORTED = "valid", "invalid_format", "incomplete", "unsupported"
UNCONFIRMED, CONFLICTING, AMBIGUOUS = "unconfirmed", "conflicting", "ambiguous"
VALIDATION_STATUSES = (VALID, INVALID_FORMAT, INCOMPLETE, UNSUPPORTED, UNCONFIRMED, CONFLICTING, AMBIGUOUS)

# ------------------------------------------------------------------------------------------- DQ-05 provenance
LAB_ORIGINATED, OCR_EXTRACTED = "lab_originated", "ocr_extracted"
PATIENT_CORRECTED, PATIENT_CONFIRMED = "patient_corrected", "patient_confirmed"
SELF_REPORTED, DEVICE_IMPORTED, CLINICIAN_RECORDED, DERIVED = (
    "self_reported", "device_imported", "clinician_recorded", "derived")
PROVENANCE_SOURCES = (LAB_ORIGINATED, OCR_EXTRACTED, PATIENT_CORRECTED, PATIENT_CONFIRMED, SELF_REPORTED,
                      DEVICE_IMPORTED, CLINICIAN_RECORDED, DERIVED)
# User-supplied or user-confirmed data is NEVER "clinically verified" (DQ-05). No value in this module says so.
VERIFICATION_STATEMENT = {
    LAB_ORIGINATED: "copied from a laboratory report; confirmed by the user; not clinically verified",
    OCR_EXTRACTED: "read from an image by text recognition; confirmed by the user; not clinically verified",
    PATIENT_CORRECTED: "corrected by the user; not clinically verified",
    PATIENT_CONFIRMED: "confirmed by the user; not clinically verified",
    SELF_REPORTED: "entered by the user; not clinically verified",
    DEVICE_IMPORTED: "imported from a device; not clinically verified",
    CLINICIAN_RECORDED: "recorded as clinician-entered; the clinician's identity is not verified by PreventVital",
    DERIVED: "calculated by PreventVital from other records",
}

# ------------------------------------------------------------------------------------------- DQ-08 missing
MISSING_STATES = ("not_recorded", "not_measured", "not_supplied", "unknown", "not_applicable", "unconfirmed",
                  "not_authorized", "deleted_or_unavailable", "pending_clinical_approval")
MISSING_TEXT = {
    "not_recorded": "No value has been recorded.",
    "not_measured": "The report says this was not measured.",
    "not_supplied": "The value was left out of the report or the entry.",
    "unknown": "Whether a value exists is unknown.",
    "not_applicable": "Not applicable here.",
    "unconfirmed": "A value exists but has not been confirmed by you.",
    "not_authorized": "Not available: the required consent or permission is missing.",
    "deleted_or_unavailable": "Not available.",
    "pending_clinical_approval": "Not available until a clinician approves this use.",
}

# Qualitative results are valid values in their own right (never converted to numbers).
QUALITATIVE = {"positive", "negative", "reactive", "non-reactive", "nonreactive", "detected", "not detected",
               "trace", "nil", "absent", "present", "+", "++", "+++", "++++"}
_NOT_MEASURED = {"not done", "nd", "not measured", "not tested", "test not done", "n/a", "na", "-", "--"}
_QUANTITY_UNITLESS = {"ratio", "index", "ph"}


def missing(state: str, *, label: str | None = None) -> dict:
    """A missing-data marker. Never a zero, never a population value, never 'normal'."""
    if state not in MISSING_STATES:
        raise ValueError(f"unknown missing-data state {state!r}")
    return {"value": None, "missing": state, "missing_text": MISSING_TEXT[state], "label": label}


def classify_value_text(text: str | None) -> dict:
    """Parse a printed result. Returns kind = quantitative | censored | qualitative | not_measured | missing |
    invalid, with the Decimal text preserved exactly as printed."""
    if text is None or not str(text).strip():
        return {"kind": "missing", "value": None, "comparator": None, "ambiguous_decimal": False}
    t = str(text).strip()
    low = re.sub(r"\s+", " ", t.lower())
    if low in _NOT_MEASURED:
        return {"kind": "not_measured", "value": None, "comparator": None, "ambiguous_decimal": False}
    if low in QUALITATIVE:
        return {"kind": "qualitative", "value": t, "comparator": None, "ambiguous_decimal": False}
    negative = t.startswith(("-", "−")) and len(t) > 1 and t[1:2].strip() != "-"
    try:
        p = parse_number(t[1:] if negative else t)  # a negative result (e.g. base excess) is valid as printed
    except NumberError:
        return {"kind": "invalid", "value": t, "comparator": None, "ambiguous_decimal": False}
    if negative and p.comparator:
        return {"kind": "invalid", "value": t, "comparator": None, "ambiguous_decimal": False}
    return {"kind": "censored" if p.comparator else "quantitative",
            "value": format(-p.value if negative else p.value, "f"),
            "comparator": p.comparator, "ambiguous_decimal": p.ambiguous_decimal}


def validate(obs: dict) -> dict:
    """DQ-01: deterministic structural validation of one normalized observation (see `lab_view`).

    Order matters: a record that is not confirmed is `unconfirmed` whatever else is true. Conflicts are added by
    the conflict detector (`conflicting`). Nothing here compares a value with any clinical limit."""
    reasons: list[str] = []
    v = obs.get("current") or {}
    parsed = classify_value_text(v.get("value"))
    if obs.get("confirmation") != "confirmed":
        reasons.append("not_confirmed_by_user")
        return {"status": UNCONFIRMED, "reasons": reasons, "value_kind": parsed["kind"]}
    if parsed["kind"] in ("missing", "not_measured"):
        return {"status": INCOMPLETE, "reasons": ["value_" + parsed["kind"]], "value_kind": parsed["kind"]}
    if parsed["kind"] == "invalid":
        return {"status": INVALID_FORMAT, "reasons": ["value_not_a_number_or_recognised_result"],
                "value_kind": "invalid"}
    if not (obs.get("dates") or {}).get("sample"):
        reasons.append("sample_date_missing")
    if parsed["kind"] in ("quantitative", "censored") and not v.get("unit"):
        reasons.append("unit_missing")
    if reasons:
        return {"status": INCOMPLETE, "reasons": reasons, "value_kind": parsed["kind"]}
    ident = obs.get("identity") or {}
    if not ident.get("test_id"):
        reasons.append("test_identity_unknown")
    if parsed["kind"] in ("quantitative", "censored") and U.get_registry().resolve(v.get("unit")) is None:
        reasons.append("unit_not_in_registry")
    if reasons:
        return {"status": UNSUPPORTED, "reasons": reasons, "value_kind": parsed["kind"]}
    if parsed["ambiguous_decimal"]:
        reasons.append("decimal_comma_ambiguous")
    if ident.get("mapping_method") == "fuzzy":
        reasons.append("test_name_matched_approximately")
    if reasons:
        return {"status": AMBIGUOUS, "reasons": reasons, "value_kind": parsed["kind"]}
    return {"status": VALID, "reasons": [], "value_kind": parsed["kind"]}


# ------------------------------------------------------------------------------------------- DQ-10 dates
def _iso(d) -> str | None:
    if d is None:
        return None
    if isinstance(d, datetime):
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)  # stored UTC by UTCDateTime
        return d.isoformat()
    return d.isoformat() if isinstance(d, date) else str(d)


def freshness(dates: dict, *, now: datetime | None = None, recency_rule: dict | None = None) -> dict:
    """DQ-10: age of the measurement only. `too_old` is decided ONLY when an approved consuming configuration
    supplies `recency_rule` = {"max_age_days": n, "approved": True, "config_id": ...}; otherwise None."""
    now = now or datetime.now(timezone.utc)
    when = dates.get("measurement") or dates.get("sample")
    if not when:
        return {"age_days": None, "basis": None, "date_status": "unknown", "too_old": None,
                "recency_rule": None}
    try:
        if len(when) == 10:
            # A date without a time has no timezone: it is "today" somewhere until it is after today's date in
            # every timezone (UTC+14 is the furthest ahead). Age is then counted in whole days, never below 0.
            d = date.fromisoformat(when)
            if d > (now.astimezone(timezone.utc) + timedelta(hours=14)).date():
                return {"age_days": (now.date() - d).days, "basis": "sample_date", "date_status": "in_future",
                        "too_old": None, "recency_rule": None}
            age = max((now.astimezone(timezone.utc).date() - d).days, 0)
            basis, precision = "sample_date", "day_timezone_unknown"
        else:
            dt = datetime.fromisoformat(when)
            if dt.tzinfo is None:
                return {"age_days": None, "basis": "measurement_time", "date_status": "timezone_unknown",
                        "too_old": None, "recency_rule": None}
            age = (now - dt).days
            basis, precision = "measurement_time", "instant"
    except ValueError:
        return {"age_days": None, "basis": None, "date_status": "invalid", "too_old": None, "recency_rule": None}
    if age < 0:
        return {"age_days": age, "basis": basis, "date_status": "in_future", "too_old": None, "recency_rule": None}
    too_old = None
    rule = None
    if recency_rule and recency_rule.get("approved") is True and isinstance(recency_rule.get("max_age_days"), int):
        too_old = age > recency_rule["max_age_days"]
        rule = {k: recency_rule.get(k) for k in ("config_id", "max_age_days")}
    return {"age_days": age, "basis": basis, "date_status": "known", "precision": precision, "too_old": too_old,
            "recency_rule": rule}


# ------------------------------------------------------------------------------------------- DQ-12 method
METHOD_FIELDS = ("assay", "specimen", "fasting_status", "device", "position", "site", "context", "collection_time")


def method_of(raw_method: dict | None) -> dict:
    """Method/context preserved exactly; a field that was not recorded stays `None` with status not_recorded.
    Nothing is inferred (a missing assay is never assumed to be the usual one)."""
    m = {k: (raw_method or {}).get(k) for k in METHOD_FIELDS}
    m["recorded_fields"] = sorted(k for k in METHOD_FIELDS if m[k] not in (None, ""))
    m["status"] = "recorded" if m["recorded_fields"] else "not_recorded"
    return m


def lab_method(obs, report) -> dict:
    """Phase 21 (OCR-11, W15): method, specimen, fasting status and collection time as printed on the report and read
    by the extractor. Only text that was actually printed is used; anything not printed stays not_recorded. The
    values are what the report says, not verified clinical facts: `source` records that."""
    ev = getattr(obs, "evidence", None) or {}
    an = getattr(report, "analysis", None) or {}

    def printed(d) -> str | None:
        if isinstance(d, dict) and d.get("text") and str(d.get("source", "")).startswith("extracted"):
            return str(d["text"])[:120]
        return None
    fasting, coll = an.get("fasting"), an.get("collection_time")
    m = method_of({"assay": printed(ev.get("method")), "specimen": printed(ev.get("specimen")),
                   "fasting_status": printed(fasting),   # printed once per report, applies to the whole sample
                   "collection_time": printed(coll)})
    m["source"] = "extracted_from_report_unverified" if m["recorded_fields"] else None
    return m


def method_compatible(a: dict, b: dict, *, required: tuple[str, ...] = ()) -> dict:
    """For rules that need a verified method: unknown -> `method_unknown`, different -> `method_incompatible`."""
    for k in required:
        if a.get(k) in (None, "") or b.get(k) in (None, ""):
            return {"status": "method_unknown", "field": k}
        if str(a[k]).strip().lower() != str(b[k]).strip().lower():
            return {"status": "method_incompatible", "field": k}
    for k in ("specimen", "fasting_status", "assay"):
        if a.get(k) and b.get(k) and str(a[k]).strip().lower() != str(b[k]).strip().lower():
            return {"status": "method_incompatible", "field": k}
    return {"status": "compatible" if not required else "verified_compatible", "field": None}


# ------------------------------------------------------------------------------------------- lab view (DQ-02)
def _loinc_category(test_id: str | None) -> str:
    from . import loinc as L
    return L.mapping(test_id)["category"]


def lab_view(obs, report, *, amendments: list[dict] | None = None, revisions: list[dict] | None = None) -> dict:
    """The normalized data-quality view of one LabObservation (any status), built from its stored layers.

    `original` is always the raw extraction exactly as stored; `current` is the confirmed snapshot (or, before
    confirmation, the effective corrected values). Every user change appears in `correction_history`."""
    raw = obs.raw or {}
    norm = obs.normalized or {}
    user = obs.user_values or {}
    conf = obs.confirmed or {}
    confirmed = obs.status == "confirmed" and report.status == "confirmed"
    if conf:
        current = {"value": conf.get("value"), "comparator": conf.get("comparator"), "unit": conf.get("unit"),
                   "reference_range_text": conf.get("reference_range_text"), "test_name": conf.get("test_name")}
        test_id, loinc = conf.get("test_id"), conf.get("loinc")
    else:
        current = {"value": user.get("value", raw.get("value_text")), "comparator": norm.get("comparator"),
                   "unit": user.get("unit", raw.get("unit_text")),
                   "reference_range_text": user.get("reference_range", raw.get("reference_range_text")),
                   "test_name": user.get("printed_name", raw.get("printed_name"))}
        test_id, loinc = user.get("test_id", norm.get("test_id")), norm.get("loinc")
    meta = report.metadata_confirmed or {}
    sample = conf.get("sample_date") or meta.get("sample_date") or (report.metadata_user or {}).get("sample_date") \
        or (report.metadata_raw or {}).get("sample_date")
    corrections = list(revisions or [])
    sources = [OCR_EXTRACTED if raw.get("source") == "ocr" else LAB_ORIGINATED]
    if user or any(r.get("observation_id") == obs.id for r in corrections):
        sources.append(PATIENT_CORRECTED)
    if confirmed:
        sources.append(PATIENT_CONFIRMED)
    if amendments:
        sources.append(PATIENT_CORRECTED)
    transformations = []
    if norm.get("canonical_unit") and norm.get("unit") and norm.get("canonical_unit") != norm.get("unit"):
        transformations.append({
            "transformation_id": "labs.normalize.catalogue_conversion", "version": "catalogue",
            "method": "catalogue factor (PENDING_REVIEW)", "status": "stored_not_relied_on",
            "original": {"value": norm.get("value"), "unit": norm.get("unit")},
            "result": {"value": norm.get("canonical_value"), "unit": norm.get("canonical_unit")},
            "evidence": {"basis": norm.get("conversion_basis")},
            "reason": "unverified analyte conversion kept for reference; data-quality readiness does not use it"})
    last_correction = None
    if amendments:
        last_correction = amendments[-1].get("created_at")
    elif corrections:
        last_correction = corrections[-1].get("created_at")
    view = {
        "dq_id": f"lab:{obs.id}", "domain": "laboratory", "observation_id": obs.id, "report_id": report.id,
        "confirmation": "confirmed" if confirmed else ("excluded" if obs.status == "rejected" else "unconfirmed"),
        "original": {"name": raw.get("printed_name"), "value": raw.get("value_text"), "unit": raw.get("unit_text"),
                     "reference_range_text": raw.get("reference_range_text"), "printed_flag": raw.get("flag_text"),
                     "source_document": report.id, "page": raw.get("page"), "extraction": raw.get("source")},
        "current": current,
        "identity": {"test_id": test_id, "loinc": loinc, "mapping_method": "user" if "test_id" in user
                     else norm.get("mapping_method"), "mapping_confidence": norm.get("mapping_confidence"),
                     "loinc_mapping_category": _loinc_category(test_id)},
        "provenance": {"sources": list(dict.fromkeys(sources)), "primary": sources[-1],
                       "verification": VERIFICATION_STATEMENT[sources[-1]], "clinically_verified": False},
        "dates": {"sample": sample, "measurement": None, "report": None,
                  "entry": _iso(obs.created_at), "confirmation": _iso(obs.confirmed_at),
                  "correction": last_correction},
        "method": lab_method(obs, report),
        "correction_history": [{"sequence": r.get("sequence"), "kind": r.get("kind"), "fields": sorted(
            (r.get("changes") or {}).keys()), "at": r.get("created_at")} for r in corrections
            if r.get("observation_id") in (None, obs.id)] + [
            {"sequence": a.get("sequence"), "kind": "amendment", "fields": sorted(a.get("fields") or []),
             "at": a.get("created_at")} for a in (amendments or [])],
        "transformations": transformations,
        "model_version": MODEL_VERSION,
    }
    view["validation"] = validate(view)
    return view


def health_view(o) -> list[dict]:
    """Normalized views of one HealthObservation (one per component, e.g. systolic and diastolic)."""
    rec = o.record or {}
    src = {"self_reported": SELF_REPORTED, "device_imported": DEVICE_IMPORTED,
           "clinician_recorded": CLINICIAN_RECORDED}.get(o.source_kind, SELF_REPORTED)
    out = []
    for comp, v in (rec.get("components") or {}).items():
        val = v.get("value") if isinstance(v, dict) else v
        unit = v.get("unit") if isinstance(v, dict) else None
        view = {
            "dq_id": f"health:{o.id}:{comp}", "domain": "vital", "observation_id": o.id, "report_id": None,
            "confirmation": "confirmed" if o.confirmation == "user_confirmed" else "unconfirmed",
            "status": o.status,
            "original": {"name": f"{o.kind}.{comp}", "value": None if val is None else str(val), "unit": unit,
                         "reference_range_text": None, "printed_flag": None, "source_document": None},
            "current": {"value": None if val is None else str(val), "comparator": None, "unit": unit},
            "identity": {"test_id": f"{o.kind}.{comp}", "loinc": None, "mapping_method": "structured_entry"},
            "provenance": {"sources": [src] + ([PATIENT_CONFIRMED] if o.confirmation == "user_confirmed"
                                               and src == DEVICE_IMPORTED else []),
                           "primary": src, "verification": VERIFICATION_STATEMENT[src],
                           "clinically_verified": False},
            "dates": {"sample": None, "measurement": _iso(o.measured_at), "report": None,
                      "entry": _iso(o.created_at), "confirmation": None, "correction": None},
            "method": method_of({"device": rec.get("device"),
                                 "position": (rec.get("context") or {}).get("position"),
                                 "site": (rec.get("context") or {}).get("arm") or rec.get("site"),
                                 "context": rec.get("context") or None, "assay": rec.get("method")}),
            "correction_history": [], "transformations": [], "supersedes": o.supersedes_id,
            "model_version": MODEL_VERSION,
        }
        view["validation"] = validate({**view, "dates": {"sample": view["dates"]["measurement"]}})
        out.append(view)
    return out
