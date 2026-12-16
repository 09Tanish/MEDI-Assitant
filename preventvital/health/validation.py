"""
Input validation and unit handling for personal health data (PR 9).

Pure functions: no database, no clock (callers pass `now`). Every rejected input raises ApiError(400) with the
fields at fault. Values are parsed as Decimal, never float, and converted to the canonical unit with exact factors.
The entered value and unit are always kept next to the canonical value.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from ..core.errors import ApiError
from . import catalogue as cat

_NUMBER = re.compile(r"^-?\d{1,6}(\.\d{1,4})?$")
FUTURE_TOLERANCE = timedelta(minutes=10)  # clock skew between the user's device and the server
EARLIEST = datetime(1900, 1, 1, tzinfo=timezone.utc)


def bad(message: str, *fields: str, code: str = "invalid_field") -> ApiError:
    return ApiError(400, code, message, fields=sorted(fields))


def decimal_value(v, field: str) -> Decimal:
    """A plain decimal number. Booleans, floats in exponent form, NaN/Infinity and very long inputs are refused."""
    if isinstance(v, bool) or v is None:
        raise bad(f"{field} must be a number.", field)
    text = str(v).strip() if isinstance(v, (int, float, str, Decimal)) else ""
    if isinstance(v, float):
        text = repr(v)
    if not _NUMBER.match(text):
        raise bad(f"{field} must be a plain number (up to 6 digits and 4 decimals).", field)
    try:
        return Decimal(text)
    except InvalidOperation as exc:  # pragma: no cover - guarded by the regex
        raise bad(f"{field} must be a number.", field) from exc


def _q(value: Decimal, places: int) -> Decimal:
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def to_canonical(comp: cat.Component, value: Decimal, unit: str) -> Decimal:
    if unit not in comp.units:
        raise bad(f"Unit '{unit}' is not accepted for {comp.label.lower()}. Use one of: {', '.join(comp.units)}.",
                  "unit", code="unit_not_supported")
    m, off = comp.units[unit]
    return _q(value * m + off, comp.places)


def parse_datetime(v, field: str, now: datetime) -> datetime:
    if not isinstance(v, str) or len(v) > 40:
        raise bad(f"{field} must be an ISO 8601 date-time.", field)
    try:
        dt = datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError as exc:
        raise bad(f"{field} must be an ISO 8601 date-time.", field) from exc
    if dt.tzinfo is None:
        raise bad(f"{field} must include a time zone (for example 2026-12-17T08:30:00+05:30).", field)
    dt = dt.astimezone(timezone.utc)
    if dt > now + FUTURE_TOLERANCE:
        raise bad(f"{field} cannot be in the future.", field)
    if dt < EARLIEST:
        raise bad(f"{field} is too far in the past.", field)
    return dt


def parse_date(v, field: str, today: date) -> date:
    if not isinstance(v, str):
        raise bad(f"{field} must be a date (YYYY-MM-DD).", field)
    try:
        d = date.fromisoformat(v)
    except ValueError as exc:
        raise bad(f"{field} must be a date (YYYY-MM-DD).", field) from exc
    if d > today or d.year < 1900:
        raise bad(f"{field} must not be in the future.", field)
    return d


def text(v, field: str, max_len: int) -> str | None:
    if v is None:
        return None
    if not isinstance(v, str):
        raise bad(f"{field} must be text.", field)
    v = " ".join(v.split())
    if len(v) > max_len:
        raise bad(f"{field} must be at most {max_len} characters.", field)
    return v or None


def _field(spec: tuple, v, field: str):
    kind = spec[0]
    if kind == "text":
        return text(v, field, spec[1])
    if kind == "enum":
        if v not in spec[1]:
            raise bad(f"{field} must be one of: {', '.join(spec[1])}.", field)
        return v
    if kind == "enums":
        if not isinstance(v, list) or len(v) > len(spec[1]) or any(x not in spec[1] for x in v):
            raise bad(f"{field} must be a list of: {', '.join(spec[1])}.", field)
        return sorted(set(v))
    lo, hi = Decimal(spec[1]), Decimal(spec[2])
    if kind == "int":
        if isinstance(v, bool) or not isinstance(v, int):
            raise bad(f"{field} must be a whole number.", field)
        if not lo <= v <= hi:
            raise bad(f"{field} must be between {lo} and {hi}.", field)
        return v
    d = decimal_value(v, field)
    if not lo <= d <= hi:
        raise bad(f"{field} must be between {lo} and {hi}.", field)
    return str(_q(d, 2).normalize()) if d != d.to_integral() else str(int(d))


def fields(schema: dict[str, tuple], data: dict, where: str) -> dict:
    unknown = set(data) - set(schema)
    if unknown:
        raise ApiError(400, "unknown_fields", f"Unknown {where} fields.", fields=sorted(unknown))
    out = {}
    for k, v in data.items():
        if v is None or v == "" or v == []:
            continue
        val = _field(schema[k], v, k)
        if val is not None:
            out[k] = val
    return out


# ------------------------------------------------------------------------------------------- vital signs
OBSERVATION_FIELDS = {"kind", "values", "unit", "measured_at", "method", "context", "note"}


def observation(data: dict, now: datetime) -> dict:
    """Validate one measurement. Returns {kind, measured_at, record} with canonical and entered values."""
    unknown = set(data) - OBSERVATION_FIELDS
    if unknown:
        raise ApiError(400, "unknown_fields", "Unknown measurement fields.", fields=sorted(unknown))
    kind = cat.KINDS.get(data.get("kind"))
    if kind is None:
        raise bad(f"kind must be one of: {', '.join(cat.KINDS)}.", "kind")
    values = data.get("values")
    if not isinstance(values, dict) or set(values) != {c.key for c in kind.components}:
        raise bad(f"values must give exactly: {', '.join(c.key for c in kind.components)}.", "values")
    unit = data.get("unit") or kind.components[0].canonical_unit
    components, entered = {}, {}
    for comp in kind.components:
        raw = decimal_value(values[comp.key], comp.key)
        canon = to_canonical(comp, raw, unit)
        lo, hi = comp.entry_limits
        if not lo <= canon <= hi:
            raise bad(f"{comp.label} of {raw} {unit} is outside what can be entered ({lo}–{hi} "
                      f"{comp.canonical_unit}). Please check for a typing error.", comp.key, code="value_out_of_range")
        components[comp.key] = {"value": str(canon), "unit": comp.canonical_unit}
        entered[comp.key] = {"value": str(raw), "unit": unit}
    if kind.key == "blood_pressure" and Decimal(components["systolic"]["value"]) <= Decimal(
            components["diastolic"]["value"]):
        raise bad("The systolic (upper) number must be higher than the diastolic (lower) number. "
                  "Please check the order.", "systolic", "diastolic", code="inconsistent_values")
    method = data.get("method") or "unknown"
    if method not in kind.methods:
        raise bad(f"method must be one of: {', '.join(kind.methods)}.", "method")
    context = data.get("context") or {}
    if not isinstance(context, dict):
        raise bad("context must be an object.", "context")
    allowed = set(kind.context) | set(kind.context_ints)
    if set(context) - allowed:
        raise ApiError(400, "unknown_fields", "Unknown context fields.", fields=sorted(set(context) - allowed))
    ctx = {}
    for k, v in context.items():
        if v is None or v == "":
            continue
        if k in kind.context:
            if v not in kind.context[k]:
                raise bad(f"{k} must be one of: {', '.join(kind.context[k])}.", k)
        else:
            lo_i, hi_i = kind.context_ints[k]
            if isinstance(v, bool) or not isinstance(v, int) or not lo_i <= v <= hi_i:
                raise bad(f"{k} must be a whole number between {lo_i} and {hi_i}.", k)
        ctx[k] = v
    measured_at = parse_datetime(data.get("measured_at"), "measured_at", now)
    record = {"kind": kind.key, "components": components, "entered": entered, "method": method, "context": ctx,
              "note": text(data.get("note"), "note", 200), "catalogue_version": cat.CATALOGUE_VERSION}
    return {"kind": kind.key, "measured_at": measured_at, "record": record}


DEVICE_FIELDS = {"name", "model", "app"}


def device(data) -> dict:
    if not isinstance(data, dict) or set(data) - DEVICE_FIELDS or not data.get("name"):
        raise bad("device must be an object with a name (and optionally model, app).", "device")
    return {k: text(data.get(k), k, 80) for k in DEVICE_FIELDS if data.get(k)}


# ---------------------------------------------------------------------------------------------- lifestyle
LIFESTYLE_FIELDS = {"domain", "recorded_for", "answers"}
_QUANTITY_WHEN_USING = {"tobacco": ("amount_per_day", "products"), "smokeless_tobacco": ("times_per_day", "products"),
                        "alcohol": ("drinking_days_per_week", "drinks_per_drinking_day")}


def lifestyle(data: dict, today: date) -> dict:
    unknown = set(data) - LIFESTYLE_FIELDS
    if unknown:
        raise ApiError(400, "unknown_fields", "Unknown lifestyle fields.", fields=sorted(unknown))
    domain = data.get("domain")
    if domain not in cat.LIFESTYLE:
        raise bad(f"domain must be one of: {', '.join(cat.LIFESTYLE)}.", "domain")
    answers = data.get("answers")
    if not isinstance(answers, dict):
        raise bad("answers must be an object.", "answers")
    clean = fields(cat.LIFESTYLE[domain], answers, "lifestyle")
    if not [k for k in clean if k != "note"]:
        raise bad("Give at least one answer.", "answers", code="missing_fields")
    status = clean.get("status")
    if status in ("never", "prefer_not_to_say"):
        given = [k for k in _QUANTITY_WHEN_USING.get(domain, ()) if k in clean] + (
            ["quit_year"] if "quit_year" in clean else [])
        if given:
            raise bad(f"Amounts and quit year apply only to current or former use (status is '{status}').", *given,
                      code="inconsistent_values")
    if status == "current" and "quit_year" in clean:
        raise bad("A quit year applies only to former use.", "quit_year", code="inconsistent_values")
    recorded_for = parse_date(data.get("recorded_for") or today.isoformat(), "recorded_for", today)
    return {"domain": domain, "recorded_for": recorded_for, "answers": clean}


# ---------------------------------------------------------------------------------------- medical history
HISTORY_FIELDS = {"category", "details", "none_reported"}


def history(data: dict) -> dict:
    unknown = set(data) - HISTORY_FIELDS
    if unknown:
        raise ApiError(400, "unknown_fields", "Unknown history fields.", fields=sorted(unknown))
    category = data.get("category")
    if category not in cat.HISTORY:
        raise bad(f"category must be one of: {', '.join(cat.HISTORY)}.", "category")
    if data.get("none_reported") is True:
        if data.get("details"):
            raise bad("Give either details or none_reported, not both.", "details", "none_reported")
        return {"category": category, "record": {"none_reported": True}}
    if data.get("none_reported") not in (None, False):
        raise bad("none_reported must be true or omitted.", "none_reported")
    details = data.get("details")
    if not isinstance(details, dict):
        raise bad("details must be an object.", "details")
    clean = fields(cat.HISTORY[category], details, "history")
    need = cat.HISTORY_REQUIRED.get(category)
    if need and not clean.get(need):
        raise bad(f"{need} is required for {category}.", need, code="missing_fields")
    if not clean:
        raise bad("Give at least one detail.", "details", code="missing_fields")
    return {"category": category, "record": {"details": clean, "none_reported": False}}


FAMILY_FIELDS = {"entry_type", "details", "answer"}


def family(data: dict) -> dict:
    unknown = set(data) - FAMILY_FIELDS
    if unknown:
        raise ApiError(400, "unknown_fields", "Unknown family history fields.", fields=sorted(unknown))
    entry_type = data.get("entry_type") or "relative_condition"
    if entry_type == "premature_cvd_answer":
        if data.get("answer") not in cat.PREMATURE_CVD_ANSWERS or data.get("details"):
            raise bad(f"answer must be one of: {', '.join(cat.PREMATURE_CVD_ANSWERS)}.", "answer")
        return {"entry_type": entry_type, "record": {"question": cat.PREMATURE_CVD_QUESTION,
                                                     "answer": data["answer"]}}
    if entry_type != "relative_condition":
        raise bad("entry_type must be relative_condition or premature_cvd_answer.", "entry_type")
    details = data.get("details")
    if not isinstance(details, dict) or data.get("answer") is not None:
        raise bad("details must be an object.", "details")
    clean = fields(cat.FAMILY, details, "family history")
    missing = [k for k in ("relative", "condition") if k not in clean]
    if missing:
        raise bad("relative and condition are required.", *missing, code="missing_fields")
    if clean["condition"] == "other" and not clean.get("condition_other"):
        raise bad("Describe the condition in condition_other.", "condition_other", code="missing_fields")
    if clean["condition"] != "other" and clean.get("condition_other"):
        raise bad("condition_other is only for condition 'other'.", "condition_other")
    return {"entry_type": entry_type, "record": {"details": clean}}


# ------------------------------------------------------------------------------------------------- goals
GOAL_FIELDS = {"title", "category", "metric", "target_value", "direction", "target_date", "note", "status"}


def goal(data: dict, today: date, *, partial: bool = False) -> dict:
    unknown = set(data) - GOAL_FIELDS
    if unknown:
        raise ApiError(400, "unknown_fields", "Unknown goal fields.", fields=sorted(unknown))
    out: dict = {}
    if not partial or "title" in data:
        t = text(data.get("title"), "title", 80)
        if not t:
            raise bad("title is required.", "title", code="missing_fields")
        out["title"] = t
    if not partial or "category" in data:
        if data.get("category") not in cat.GOAL_CATEGORIES:
            raise bad(f"category must be one of: {', '.join(cat.GOAL_CATEGORIES)}.", "category")
        out["category"] = data["category"]
    if "status" in data:
        if data["status"] not in cat.GOAL_STATUSES:
            raise bad(f"status must be one of: {', '.join(cat.GOAL_STATUSES)}.", "status")
        out["status"] = data["status"]
    if "note" in data:
        out["note"] = text(data.get("note"), "note", 200)
    if "target_date" in data and data["target_date"]:
        try:
            out["target_date"] = date.fromisoformat(str(data["target_date"])).isoformat()
        except ValueError as exc:
            raise bad("target_date must be a date (YYYY-MM-DD).", "target_date") from exc
    metric = data.get("metric")
    if metric:
        if metric not in cat.GOAL_METRICS:
            raise bad(f"metric must be one of: {', '.join(cat.GOAL_METRICS)} (blood pressure, heart rate and oxygen "
                      "targets are for your clinician to set).", "metric")
        target = decimal_value(data.get("target_value"), "target_value")
        lo, hi = _metric_bounds(metric)
        if not lo <= target <= hi:
            raise bad(f"target_value must be between {lo} and {hi}.", "target_value")
        if data.get("direction") not in ("at_least", "at_most"):
            raise bad("direction must be at_least or at_most.", "direction")
        out.update(metric=metric, target_value=str(target), direction=data["direction"],
                   unit=cat.GOAL_METRICS[metric][1])
    elif any(data.get(k) is not None for k in ("target_value", "direction")):
        raise bad("target_value and direction need a metric.", "metric", code="missing_fields")
    elif partial and "metric" in data:
        out.update(metric=None, target_value=None, direction=None, unit=None)
    return out


def _metric_bounds(metric: str) -> tuple[Decimal, Decimal]:
    if metric in cat.KINDS:
        return cat.KINDS[metric].components[0].entry_limits
    if metric == "readings_per_week":
        return Decimal(0), Decimal(100)
    domain = cat.GOAL_METRICS[metric][0]
    key = "duration_hours" if metric == "sleep_duration_hours" else metric
    spec = cat.LIFESTYLE[domain][key]
    return Decimal(spec[1]), Decimal(spec[2])


CHECKIN_FIELDS = {"note", "self_assessment"}
SELF_ASSESSMENT = ("on_track", "partly", "not_this_time", "prefer_not_to_say")


def checkin(data: dict) -> dict:
    unknown = set(data) - CHECKIN_FIELDS
    if unknown:
        raise ApiError(400, "unknown_fields", "Unknown check-in fields.", fields=sorted(unknown))
    sa = data.get("self_assessment")
    if sa not in SELF_ASSESSMENT:
        raise bad(f"self_assessment must be one of: {', '.join(SELF_ASSESSMENT)}.", "self_assessment")
    return {"self_assessment": sa, "note": text(data.get("note"), "note", 200)}
