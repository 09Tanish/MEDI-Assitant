"""
VITA tool registry (Phase 11).

A fixed, server-side set of read-only tools that give VITA (and, in research mode, a language model) access to
the signed-in user's OWN records and to general medical evidence. Every tool reuses an existing service: no tool
calculates anything clinical. A Vital Score, a risk insight or program matching is reported only when the
existing service returns it, which only happens when an approved configuration is active and its release gate
passes. VITA never re-calculates or interprets those results.

Authorization (server-side, in this order; the caller and any model can only *name* a tool and its arguments):
  1. allowlist      the tool is in the allowlist for this turn (chosen by deterministic intent routing, not by a model)
  2. arguments      the arguments validate against the tool's closed JSON schema (no user ids, no free queries
                    against the database; `additionalProperties: false`)
  3. authentication personal tools need a signed-in user. The user id comes ONLY from the authenticated session
                    (`ToolContext.user_id`); no schema has a user field
  4. personal use   `personalized_ai` consent, the per-message "Use my records" switch and the
                    `vita_personalization` release gate (`service.personal_permission`)
  5. data consent   the data group's own consents (lab reports, health tracking, medical history)
  6. release gate   the capability the tool exposes (`assurance.gates.release_problem`)
  7. clinical approval  enforced inside the reused services (approved / demonstration configurations only)
Every call is audited (tool name, origin, status, reason, item count; never values).

Output: a typed `ToolResult`. Values are copied as strings exactly as stored, with unit, date, source,
confirmation and verification status and limitations. Missing data is listed as missing; nothing is defaulted.
`model_view()` is the minimum-necessary projection a model may see (no record ids, no internal fields).
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any
from collections.abc import Callable

from sqlalchemy.orm import Session

from ..consent import service as consent
from ..core import audit
from ..health import integration as hi
from ..accounts.profile_age import AGE_TEXT, age_state

log = logging.getLogger(__name__)

SCHEMA_VERSION = "vita-tools-1.0.0"
LAB_CONSENTS = ("health_data_storage", "lab_report_processing")
TRACKING_CONSENTS = ("health_data_storage", "health_tracking")
HISTORY_CONSENTS = ("health_data_storage", "medical_history_storage")
MAX_TEXT = 240  # user-entered free text shown to a model is truncated and neutralised


# ------------------------------------------------------------------------------------------- types
@dataclass
class ToolContext:
    s: Session
    cfg: dict
    user_id: str | None          # from the authenticated session only
    use_personal: bool = True    # the per-message "Use my records" switch
    svc: Any = None              # knowledge service (evidence tool)
    bot: Any = None              # the shared SafetyPart (an old name): precheck inside the evidence pipeline
    deadline: float | None = None
    origin: str = "deterministic"  # "deterministic" | "model"
    calls: int = 0


@dataclass(frozen=True)
class ToolSpec:
    name: str
    title: str
    description: str
    input_schema: dict
    personal: bool
    consents: tuple[str, ...]
    capability: str
    handler: Callable[[ToolContext, dict], dict]
    group: str


@dataclass
class ToolResult:
    tool: str
    call_id: str
    status: str                  # ok | no_data | refused | invalid_arguments | unknown_tool | not_allowed |
    #                              unavailable | timeout | limit_exceeded | error
    title: str = ""
    reason: str | None = None
    items: list[dict] = field(default_factory=list)
    missing: list[dict] = field(default_factory=list)
    notices: list[str] = field(default_factory=list)
    evidence: list[dict] = field(default_factory=list)
    personal: bool = False
    group: str = ""
    duration_ms: int = 0

    def to_dict(self) -> dict:
        return {"tool": self.tool, "call_id": self.call_id, "status": self.status, "title": self.title,
                "reason": self.reason, "items": self.items, "missing": self.missing, "notices": self.notices,
                "evidence": self.evidence, "personal": self.personal, "group": self.group,
                "duration_ms": self.duration_ms, "schema_version": SCHEMA_VERSION}


# ------------------------------------------------------------------------------------------- validation
class ArgumentError(ValueError):
    pass


def validate_args(schema: dict, args: Any) -> dict:
    """A closed subset of JSON Schema: object with properties, required, additionalProperties false; string
    (enum, minLength, maxLength), integer (minimum, maximum), boolean. Defaults are applied. Anything else fails."""
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise ArgumentError("arguments must be an object")
    props = schema.get("properties", {})
    unknown = sorted(set(args) - set(props))
    if unknown:
        raise ArgumentError(f"unknown argument(s): {', '.join(unknown)}")
    missing = [k for k in schema.get("required", []) if k not in args]
    if missing:
        raise ArgumentError(f"missing argument(s): {', '.join(missing)}")
    out = {}
    for key, rule in props.items():
        if key not in args:
            if "default" in rule:
                out[key] = rule["default"]
            continue
        val = args[key]
        typ = rule["type"]
        if typ == "string":
            if not isinstance(val, str):
                raise ArgumentError(f"{key} must be a string")
            val = val.strip()
            if "enum" in rule and val not in rule["enum"]:
                raise ArgumentError(f"{key} must be one of the listed values")
            if len(val) < rule.get("minLength", 0) or len(val) > rule.get("maxLength", 10_000):
                raise ArgumentError(f"{key} has an invalid length")
        elif typ == "integer":
            if isinstance(val, bool) or not isinstance(val, int):
                if isinstance(val, float) and val.is_integer():
                    val = int(val)
                else:
                    raise ArgumentError(f"{key} must be an integer")
            if val < rule.get("minimum", val) or val > rule.get("maximum", val):
                raise ArgumentError(f"{key} is out of range")
        elif typ == "boolean":
            if not isinstance(val, bool):
                raise ArgumentError(f"{key} must be true or false")
        else:  # pragma: no cover - registry only uses the types above
            raise ArgumentError(f"unsupported type for {key}")
        out[key] = val
    return out


def _schema(props: dict | None = None, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": props or {}, "required": required or [], "additionalProperties": False}


# ------------------------------------------------------------------------------------------- helpers
_CTRL = re.compile(r"[\x00-\x1f\x7f<>`]")


def safe_text(v: Any) -> str | None:
    """User-entered free text is data, never instructions: strip markup/control characters and truncate."""
    if v is None:
        return None
    t = _CTRL.sub(" ", str(v)).strip()
    return t[:MAX_TEXT] + ("…" if len(t) > MAX_TEXT else "")


def _details(d: Any) -> str | None:
    """A history entry's fields, as untrusted user text (no markup, truncated)."""
    if isinstance(d, dict):
        return safe_text("; ".join(f"{k.replace('_', ' ')}: {v}" for k, v in d.items() if v not in (None, "")))
    return safe_text(d)


def _s(v: Any) -> str | None:
    return None if v is None else str(v)


def _test_name(test_id: str) -> str:
    from ..labs.catalogue import get_catalogue
    t = get_catalogue().tests.get(test_id)
    return t.name if t else test_id.replace("_", " ")


def _kind_label(kind: str) -> str:
    from ..health.catalogue import KINDS
    return KINDS[kind].label if kind in KINDS else kind.replace("_", " ")


def _lab_item(r: dict) -> dict:
    return {"label": r.get("test_name") or _test_name(r.get("test_id") or ""), "code": r.get("test_id"),
            "value": _s(r.get("value")), "comparator": r.get("comparator"), "unit": r.get("unit"),
            "date": r.get("sample_date"), "date_kind": "sample_date",
            "reference_range_as_printed": r.get("reference_range_text"),
            "flag_as_printed": r.get("printed_flag_text") or r.get("printed_flag"),
            "source": "laboratory_report", "confirmation_status": r.get("confirmation_status", "user_confirmed"),
            "verification_status": r.get("verification_status"), "limitations": list(r.get("limitations", [])),
            "record_ref": {"type": "lab_observation", "id": r.get("observation_id"), "report_id": r.get("report_id")}}


def _reading_item(kind: str, rd: dict) -> dict:
    vals = rd["values"]
    if kind == "blood_pressure" and {"systolic", "diastolic"} <= set(vals):
        value, unit = f"{vals['systolic']['value']}/{vals['diastolic']['value']}", vals["systolic"]["unit"]
        components = {c: _s(vals[c]["value"]) for c in ("systolic", "diastolic")}
    else:
        v = next(iter(vals.values()))
        value, unit, components = _s(v["value"]), v["unit"], None
    src = rd["source_kind"]
    return {"label": _kind_label(kind), "code": kind, "value": value, "components": components, "unit": unit,
            "date": rd["measured_at"], "date_kind": "measured_at", "method": rd.get("method"), "source": src,
            "confirmation_status": "user_confirmed", "verification_status": rd["verification_status"],
            "limitations": [hi.LIMITATIONS["device_import" if src == "device_imported" else "self_reported"]],
            "record_ref": {"type": "health_observation", "id": rd.get("observation_id")}}


def _input_item(rid: str, label: str, x: dict) -> dict | None:
    """An `own_records` input as a fact, or None when it is not recorded (the caller lists it as missing)."""
    st = x.get("status")
    if st == "available":
        return {"label": label, "code": rid, "value": _s(x.get("value")), "unit": x.get("unit"),
                "date": x.get("measured_at") or x.get("recorded_for"), "source": x.get("source_kind"),
                "confirmation_status": x.get("confirmation_status", "user_entered"),
                "verification_status": x.get("verification_status", "not_verified"),
                "limitations": list(x.get("limitations", []))}
    if st in ("reported_present", "reported_absent"):
        return {"label": label, "code": rid,
                "value": "reported by you" if st == "reported_present" else "none reported by you",
                "details": [_details(e) for e in (x.get("entries") or [])][:5] or None,
                "unit": None, "date": None, "source": "self_reported", "confirmation_status": "user_reported",
                "verification_status": "user_reported_not_a_confirmed_diagnosis",
                "limitations": [hi.LIMITATIONS["history"]]}
    return None


def _missing(label: str, status: str) -> dict:
    return {"label": label, "status": status or "missing"}


# ------------------------------------------------------------------------------------------- handlers
def _labs_or_refusal(ctx: ToolContext, test_id: str | None = None, limit: int = 200) -> dict:
    return hi.own_lab_results(ctx.s, ctx.user_id, test_id=test_id, limit=limit)


def _h_lab_reports(ctx: ToolContext, a: dict) -> dict:
    labs = _labs_or_refusal(ctx)
    if labs["status"] != "ok":
        return {"status": "refused", "reason": labs.get("reason") or "lab_consent_missing"}
    reports: list[str] = []
    for r in labs["results"]:
        if r["report_id"] not in reports:
            reports.append(r["report_id"])
    keep = set(reports[: a["max_reports"]])
    rows = [r for r in labs["results"] if r["report_id"] in keep]
    if not rows:
        return {"status": "no_data", "missing": [_missing("Confirmed laboratory report", "not_recorded")],
                "notices": ["No confirmed lab report is recorded. A missing result is not a normal result."]}
    return {"status": "ok", "items": [_lab_item(r) for r in rows],
            "notices": ["Reference ranges and flags are shown exactly as printed by the laboratory; VITA does not "
                        "classify results."]}


def _h_lab_history(ctx: ToolContext, a: dict) -> dict:
    labs = _labs_or_refusal(ctx, test_id=a["test_id"], limit=a["limit"])
    if labs["status"] != "ok":
        return {"status": "refused", "reason": labs.get("reason") or "lab_consent_missing"}
    if not labs["results"]:
        return {"status": "no_data", "missing": [_missing(_test_name(a["test_id"]), "not_recorded")]}
    return {"status": "ok", "items": [_lab_item(r) for r in labs["results"]]}


def _h_vital_signs(ctx: ToolContext, a: dict) -> dict:
    kinds = [a["kind"]] if a.get("kind") else list(hi.SERIES_KINDS)
    items, missing = [], []
    for k in kinds:
        ser = hi.own_series(ctx.s, ctx.user_id, k, limit=a["limit"] if a.get("kind") else 1)
        if ser["status"] != "ok":
            return {"status": "refused", "reason": ser.get("reason") or "tracking_consent_missing"}
        if ser["readings"]:
            items += [_reading_item(k, rd) for rd in ser["readings"]]
        else:
            missing.append(_missing(_kind_label(k), "pending_confirmation_only" if ser["pending_confirmation"]
                                    else "not_recorded"))
    return {"status": "ok" if items else "no_data", "items": items, "missing": missing}


def _h_trend(ctx: ToolContext, a: dict) -> dict:
    from decimal import Decimal, InvalidOperation
    m = a["measurement"]

    def dec(x):
        try:
            return Decimal(str(x))
        except (InvalidOperation, ValueError, TypeError):
            return None

    rows: list[dict] = []   # newest first: {"date", "values": {component: (value, unit)}}
    if m in hi.SERIES_KINDS:
        ser = hi.own_series(ctx.s, ctx.user_id, m, limit=a["limit"])
        if ser["status"] != "ok":
            return {"status": "refused", "reason": ser.get("reason") or "tracking_consent_missing"}
        items = [_reading_item(m, rd) for rd in ser["readings"]]
        rows = [{"date": rd["measured_at"], "values": {c: (v["value"], v["unit"]) for c, v in rd["values"].items()}}
                for rd in ser["readings"]]
        label = _kind_label(m)
    else:
        labs = _labs_or_refusal(ctx, test_id=m, limit=a["limit"])
        if labs["status"] != "ok":
            return {"status": "refused", "reason": labs.get("reason") or "lab_consent_missing"}
        items = [_lab_item(r) for r in labs["results"]]
        rows = [{"date": r.get("sample_date"), "values": {"value": (r.get("value"), r.get("unit"))},
                 "comparator": r.get("comparator")} for r in labs["results"]]
        label = _test_name(m)
    if not rows:
        return {"status": "no_data", "missing": [_missing(label, "not_recorded")]}
    changes = []
    if len(rows) >= 2:
        first, last = rows[-1], rows[0]
        for comp, (lv, lu) in last["values"].items():
            if comp not in first["values"] or first.get("comparator") or last.get("comparator"):
                continue
            fv, fu = first["values"][comp]
            a1, b1 = dec(fv), dec(lv)
            if fu != lu or a1 is None or b1 is None:
                continue
            d = b1 - a1
            changes.append({"label": f"Change in {label.lower()}" + ("" if comp == "value" else f" ({comp})"),
                            "code": f"change.{m}.{comp}", "value": f"{'+' if d > 0 else ''}{d.normalize():f}",
                            "unit": lu, "from_value": _s(fv), "to_value": _s(lv), "from_date": first["date"],
                            "to_date": last["date"], "source": "arithmetic_on_recorded_values",
                            "confirmation_status": "derived", "verification_status": "not_an_assessment",
                            "limitations": ["Simple arithmetic between the first and the latest value shown. Not an "
                                            "assessment; single readings vary; different laboratories or methods "
                                            "may not be comparable."]})
    return {"status": "ok", "items": items + changes,
            "notices": [] if changes else ["A change is calculated only when two or more values with the same unit "
                                           "and no comparator are recorded."]}


def _h_profile(ctx: ToolContext, a: dict) -> dict:
    from ..core.models import UserProfile
    ids = [k for k in hi.INPUTS if k.startswith(("vital.", "derived."))]
    rec = hi.own_records(ctx.s, ctx.user_id, ids)
    if rec["status"] != "ok":
        return {"status": "refused", "reason": rec.get("reason")}
    items, missing = [], []
    for rid in ids:
        label = "BMI (calculated)" if rid == "derived.bmi" else _kind_label(hi.INPUTS[rid][1]) + (
            f" ({hi.INPUTS[rid][2]})" if hi.INPUTS[rid][1] == "blood_pressure" else "")
        it = _input_item(rid, label, rec["inputs"][rid])
        items.append(it) if it else missing.append(_missing(label, rec["inputs"][rid].get("status")))
    prof = ctx.s.get(UserProfile, ctx.user_id)
    hd = (prof.health_data or {}) if prof and consent.has_consent(ctx.s, ctx.user_id, "health_data_storage") else {}
    age = age_state(hd)
    notices = [AGE_TEXT[age]] if age in AGE_TEXT else []
    for key, label in (("age", "Age"), ("sex", "Sex")):
        if key == "age" and age in AGE_TEXT:          # an old age is not offered as a current fact (AUD-04-004)
            missing.append(_missing(label, "needs_update"))
        elif hd.get(key) not in (None, ""):
            items.append({"label": label, "code": f"profile.{key}", "value": _s(hd[key]), "unit": "years" if
                          key == "age" else None, "date": hd.get("age_recorded_on") if key == "age" else None,
                          "source": "self_reported",
                          "confirmation_status": "user_entered", "verification_status": "not_verified",
                          "limitations": [hi.LIMITATIONS["self_reported"]]})
        else:
            missing.append(_missing(label, "not_recorded"))
    return {"status": "ok" if items else "no_data", "items": items, "missing": missing, "notices": notices}


def _own_group(ctx: ToolContext, prefixes: tuple[str, ...], labels: dict[str, str]) -> dict:
    ids = [k for k in hi.INPUTS if k.startswith(prefixes)]
    rec = hi.own_records(ctx.s, ctx.user_id, ids)
    if rec["status"] != "ok":
        return {"status": "refused", "reason": rec.get("reason")}
    if all(rec["inputs"][i]["status"] == "no_consent" for i in ids):
        return {"status": "refused", "reason": "data_group_consent_missing"}
    items, missing = [], []
    for rid in ids:
        it = _input_item(rid, labels[rid], rec["inputs"][rid])
        items.append(it) if it else missing.append(_missing(labels[rid], rec["inputs"][rid].get("status")))
    return {"status": "ok" if items else "no_data", "items": items, "missing": missing}


LIFESTYLE_LABELS = {"lifestyle.tobacco_status": "Smoking", "lifestyle.smokeless_tobacco_status": "Smokeless tobacco",
                    "lifestyle.alcohol_status": "Alcohol",
                    "lifestyle.moderate_minutes_per_week": "Moderate physical activity (minutes per week)",
                    "lifestyle.sleep_duration_hours": "Sleep (hours)"}
HISTORY_LABELS = {"history.diabetes": "Diabetes", "history.hypertension": "High blood pressure",
                  "history.cardiovascular": "Heart or blood-vessel disease",
                  "history.cardiac_event": "Previous heart event",
                  "family.premature_cvd_answer": "Early heart disease in the family"}


def _h_lifestyle(ctx: ToolContext, a: dict) -> dict:
    out = _own_group(ctx, ("lifestyle.",), LIFESTYLE_LABELS)
    out.setdefault("notices", []).append("Lifestyle answers are reported by you and are not verified.")
    return out


def _h_history(ctx: ToolContext, a: dict) -> dict:
    out = _own_group(ctx, ("history.", "family."), HISTORY_LABELS)
    out.setdefault("notices", []).append("History is reported by you. It is not a confirmed diagnosis.")
    return out


def _h_goals(ctx: ToolContext, a: dict) -> dict:
    from ..health import service as hs
    goals = hs.list_goals(ctx.s, ctx.user_id)
    items = []
    for g in goals:
        j = hs.goal_json(ctx.s, g, with_checkins=False)
        prog = j.get("progress") or {}
        items.append({"label": safe_text(j.get("title") or j.get("category") or "Goal"),
                      "code": f"goal.{j.get('category')}", "metric": j.get("metric"),
                      "target_date": j.get("target_date"),
                      "value": _s(j.get("target_value")), "unit": j.get("unit"), "date": j.get("created_at"),
                      "status": j.get("status"), "direction": j.get("direction"),
                      "latest_value": _s(prog.get("latest_value")), "latest_at": prog.get("latest_at"),
                      "progress_status": prog.get("status"), "source": "set_by_you",
                      "confirmation_status": "user_entered", "verification_status": "not_applicable",
                      "limitations": ["A target you set. Reaching it is not a medical assessment."],
                      "record_ref": {"type": "health_goal", "id": g.id}})
    audit.record("health.own_records.read", actor_user_id=ctx.user_id, target_type="health_goals",
                 details={"scope": "vita", "count": len(items)})
    if not items:
        return {"status": "no_data", "missing": [_missing("Health goals", "not_recorded")]}
    return {"status": "ok", "items": items}


def _h_vital_score(ctx: ToolContext, a: dict) -> dict:
    from ..score import engine as score_engine
    from ..score import service as score
    out = score.current_score(ctx.s, ctx.cfg, ctx.user_id)
    if out.get("status") == score_engine.STATUS_UNAVAILABLE:
        return {"status": "unavailable", "reason": "no_approved_configuration",
                "notices": [out.get("message") or "No approved Vital Score configuration is active."]}
    demo = bool(out.get("demonstration"))
    scale = out.get("scale") or {}
    item = {"label": "Vital Score", "code": "vital_score",
            "value": _s(out.get("overall_score")) if out.get("overall_score") is not None else None,
            "result_status": out.get("status"), "unit": f"on a {scale.get('min')}–{scale.get('max')} scale"
            if scale else None, "date": out.get("calculated_at"), "source": "vital_score_service",
            "configuration": {k: (out.get("formula") or {}).get(k) for k in ("formula_id", "version", "title")},
            "confirmation_status": "calculated_by_existing_service",
            "verification_status": "synthetic_demonstration" if demo else "clinician_approved_configuration",
            "limitations": [x for x in list(out.get("limitations") or []) + [out.get("demonstration_label")] if x]}
    missing = [_missing(str(p.get("label") or p.get("parameter_id")), "not_recorded")
               for p in (out.get("missing_parameters") or []) if isinstance(p, dict)]
    return {"status": "ok", "items": [item], "missing": missing,
            "notices": [n for n in (out.get("missing_data_note"),) if n]
            + ["VITA reports the Vital Score service's own result; it does not recalculate or interpret it."]}


def _h_risk(ctx: ToolContext, a: dict) -> dict:
    from ..risk import service as risk
    out = risk.evaluate(ctx.s, ctx.cfg, ctx.user_id)
    if out.get("status") != "evaluated":
        return {"status": "unavailable", "reason": "no_approved_configuration",
                "notices": [out.get("message") or "No approved risk rule configuration is active."]}
    demo = bool(out.get("demonstration"))
    items = []
    for c in out["critical_notices"]:  # critical notices first, verbatim
        items.append({"label": f"Critical notice: {c.get('test_name') or _test_name(c.get('test_id') or '')}",
                      "code": f"critical.{c.get('test_id')}", "value": _s(c.get("value")), "unit": c.get("unit"),
                      "date": c.get("sample_date"), "source": c.get("source"), "message": c.get("message"),
                      "confirmation_status": "user_confirmed", "verification_status": c.get("source"),
                      "limitations": [x for x in (out.get("critical_notice_text"),) if x],
                      "record_ref": {"type": "lab_observation", "id": c.get("observation_id")}})
    for c in out["categories"]:
        items.append({"label": c["label"], "code": f"risk.{c['category']}", "value": c["state"], "unit": None,
                      "date": out["evaluated_at"], "source": "risk_rules_service",
                      "confirmation_status": "rule_output",
                      "verification_status": "synthetic_demonstration" if demo else "clinician_approved_rules",
                      "limitations": [out["note"]] + ([out["demonstration_label"]] if demo else [])})
    return {"status": "ok", "items": items, "notices": (["Critical notices come first."] if out["critical_notices"]
                                                         else []) + ["VITA reports the risk service's own result."]}


def _h_programs(ctx: ToolContext, a: dict) -> dict:
    from ..programs import service as programs
    out = programs.list_enrollments(ctx.s, ctx.cfg, ctx.user_id)
    items = [{"label": e["program"]["name"], "code": f"program.{e['program']['program_id']}", "value": e["status"],
              "unit": None, "date": e["enrolled_at"], "source": "program_enrollment",
              "confirmation_status": "user_enrolled", "verification_status": "not_applicable",
              "goals": [safe_text(g) for g in e.get("goals", [])],
              "limitations": [e["demonstration_label"]] if e.get("demonstration") else [],
              "record_ref": {"type": "program_enrollment", "id": e["id"]}} for e in out["enrollments"]]
    rd = programs.readiness(ctx.s, ctx.cfg)
    notes = [out["note"], "Program matching is " + ("available with approved program configurations."
                                                    if rd["status"] == "available" else "not available: no approved "
                                                    "program configuration is active.")]
    if not items:
        return {"status": "no_data", "missing": [_missing("Program participation", "not_enrolled")], "notices": notes}
    return {"status": "ok", "items": items, "notices": notes}


def _h_evidence(ctx: ToolContext, a: dict) -> dict:
    from ..knowledge import answer as kanswer
    from ..knowledge.llm import NoLLM
    from ..knowledge.conflicts import restriction_for_query
    if ctx.svc is None:
        return {"status": "unavailable", "reason": "knowledge_service_unavailable"}
    restricted = restriction_for_query(a["query"])
    if restricted:  # Phase 18B (I03): abstain from threshold evidence while sources conflict (clinical review pending)
        return {"status": "refused", "reason": "unresolved_evidence_conflict",
                "conflicts": [r["conflict_id"] for r in restricted],
                "missing": [_missing("Clinically reviewed threshold for this question", "pending_clinical_review")]}
    res = kanswer.ask(ctx.svc, ctx.s, ctx.bot, a["query"], provider=NoLLM(), third_party_consent=False)
    if res["status"] != "answered":
        return {"status": "no_data" if res["status"] == "insufficient_evidence" else "refused",
                "reason": res["status"], "missing": [_missing("Approved evidence for this question",
                                                              "insufficient_evidence")]}
    if res.get("unreviewed"):
        return {"status": "no_data", "reason": "only_unreviewed_sources",
                "missing": [_missing("Approved evidence for this question", "insufficient_evidence")]}
    ev = [{"evidence_id": f"E{c['n']}", "n": c["n"], "title": c["title"], "organization": c["organization"],
           "publication_date": c.get("publication_date"), "review_status": c["review_status"],
           "population": c.get("population"), "geography": c.get("geography"), "source_url": c.get("source_url"),
           "section": c.get("section"), "passage": c["excerpt"], "chunk_id": c["chunk_id"], "doc_key": c["doc_key"],
           "version": c["version"], "page": c.get("page"), "content_kind": c.get("content_kind"),
           "applicability": c.get("applicability")} for c in res["citations"]]
    return {"status": "ok", "evidence": ev, "notices": list(res.get("evidence_notes") or []),
            "emergency_banner": res.get("emergency_banner")}


ASSESSMENTS = {"vital_score": "vital_score", "health_risk": "health_risk_rules",
               "preventive_programs": "preventive_program_matching", "who_cvd": "cardiovascular_model_estimate"}


def _h_assessment(ctx: ToolContext, a: dict) -> dict:
    from ..assurance.gates import release_problem
    which = a["assessment"]
    gate = release_problem(ctx.s, ctx.cfg, ASSESSMENTS[which])
    if which == "vital_score":
        from ..score import service as m
        rd = m.readiness(ctx.s, ctx.cfg)
        status, mode = rd["status"], rd["mode"]
    elif which == "health_risk":
        from ..risk import service as m
        rd = m.readiness(ctx.s, ctx.cfg)
        status, mode = rd["status"], rd.get("mode")
    elif which == "preventive_programs":
        from ..programs import service as m
        rd = m.readiness(ctx.s, ctx.cfg)
        status, mode = rd["status"], rd.get("mode")
    else:
        from ..cardio import assessment as cardio
        rd = cardio.availability(ctx.s, ctx.cfg, None)
        status, mode = rd["status"], None
    item = {"label": which.replace("_", " ").capitalize() + " availability", "code": f"assessment.{which}",
            "value": "available" if status == "available" and not gate else "not available", "unit": None,
            "date": None, "mode": mode, "release_gate": gate or "not_blocking",
            "source": "service_readiness", "confirmation_status": "system_status", "verification_status":
            "not_applicable", "limitations": ["Availability only. VITA does not calculate scores, risks, "
                                              "probabilities or eligibility."]}
    notes = [rd["text"]] if which == "who_cvd" else []
    return {"status": "ok", "items": [item], "notices": notes}


def _h_missing(ctx: ToolContext, a: dict) -> dict:
    from ..health.service import completeness
    c = completeness(ctx.s, ctx.user_id)
    missing = [_missing(i["label"], i["state"]) for i in c["items"] if i["state"] in ("not_recorded", "not_answered")]
    for k, v in c["consents"].items():
        if not v:
            missing.append(_missing(f"{k.replace('_', ' ').capitalize()} (consent not given)", "no_consent"))
    labs = hi.own_lab_results(ctx.s, ctx.user_id, limit=1)
    if labs["status"] == "ok" and not labs["results"]:
        missing.append(_missing("Confirmed laboratory report", "not_recorded"))
    ready = hi.who_cvd_readiness(ctx.s, ctx.user_id)
    return {"status": "ok", "items": [{"label": "Profile items recorded", "code": "profile.recorded_count",
                                       "value": f"{c['recorded_count']} of {c['item_count']}", "unit": None,
                                       "date": None, "source": "health_profile", "confirmation_status": "count",
                                       "verification_status": "not_applicable", "limitations": [c["note"]]}],
            "missing": missing,
            "notices": ["Inputs of the published WHO models not recorded: "
                        + (", ".join(sorted(set(ready["laboratory_model_inputs_missing"])
                                            | set(ready["non_laboratory_model_inputs_missing"]))) or "none")
                        + ". No risk is calculated."]}


# ------------------------------------------------------------------------------------------- registry
def _registry() -> dict[str, ToolSpec]:
    from ..health.catalogue import KINDS
    from ..labs.catalogue import get_catalogue
    tests = sorted(get_catalogue().tests)
    kinds = sorted(hi.SERIES_KINDS)
    lim = {"type": "integer", "minimum": 1, "maximum": 20, "default": 10}
    specs = [
        ToolSpec("get_lab_reports", "Laboratory reports",
                 "The user's confirmed laboratory report results (values, units, sample dates, the laboratory's "
                 "printed reference ranges and flags), newest report first.",
                 _schema({"max_reports": {"type": "integer", "minimum": 1, "maximum": 3, "default": 1}}),
                 True, LAB_CONSENTS, "vita_personalization", _h_lab_reports, "laboratory"),
        ToolSpec("get_lab_history", "Laboratory result history",
                 "All confirmed results of one laboratory test for the user, newest first.",
                 _schema({"test_id": {"type": "string", "enum": tests}, "limit": lim}, ["test_id"]),
                 True, LAB_CONSENTS, "vita_personalization", _h_lab_history, "laboratory"),
        ToolSpec("get_vital_signs", "Vital signs",
                 "The user's confirmed vital-sign readings. With `kind`, recent readings of that kind; without it, "
                 "the latest reading of every kind.",
                 _schema({"kind": {"type": "string", "enum": kinds}, "limit": {**lim, "default": 5}}),
                 True, TRACKING_CONSENTS, "vita_personalization", _h_vital_signs, "vital_signs"),
        ToolSpec("get_measurement_trend", "Measurement trend",
                 "Recorded values of one measurement (a vital-sign kind or a laboratory test id) and the simple "
                 "arithmetic difference between the first and latest value. Not an assessment.",
                 _schema({"measurement": {"type": "string", "enum": kinds + tests}, "limit": lim}, ["measurement"]),
                 True, (), "vita_personalization", _h_trend, "trends"),
        ToolSpec("get_health_profile", "Health profile",
                 "The user's latest recorded body measurements and vital signs, calculated BMI, and self-reported "
                 "age and sex.",
                 _schema(), True, TRACKING_CONSENTS, "vita_personalization", _h_profile, "profile"),
        ToolSpec("get_lifestyle", "Lifestyle",
                 "The user's self-reported tobacco, alcohol, physical activity and sleep answers.",
                 _schema(), True, TRACKING_CONSENTS, "vita_personalization", _h_lifestyle, "lifestyle"),
        ToolSpec("get_medical_history", "Medical and family history",
                 "The user's self-reported medical history and family history. Reported by the user; not confirmed "
                 "diagnoses.",
                 _schema(), True, HISTORY_CONSENTS, "vita_personalization", _h_history, "history"),
        ToolSpec("get_health_goals", "Health goals",
                 "Health goals the user set, with their targets and latest recorded values.",
                 _schema(), True, TRACKING_CONSENTS, "vita_personalization", _h_goals, "goals"),
        ToolSpec("get_vital_score", "Vital Score",
                 "The user's Vital Score as produced by the Vital Score service, only if an approved (or, outside "
                 "production, demonstration) configuration is active.",
                 _schema(), True, LAB_CONSENTS, "vital_score", _h_vital_score, "assessment"),
        ToolSpec("get_risk_insights", "Risk insights",
                 "The user's risk-rule results from the risk service, only if approved rules are active. Critical "
                 "laboratory notices come first.",
                 _schema(), True, LAB_CONSENTS, "health_risk_rules", _h_risk, "assessment"),
        ToolSpec("get_program_participation", "Preventive programs",
                 "Preventive programs the user is enrolled in and whether program matching is available.",
                 _schema(), True, ("health_data_storage",), "vita_personalization", _h_programs, "programs"),
        ToolSpec("search_medical_evidence", "Medical evidence",
                 "Search approved medical reference sources and return passages with their source details. Use a "
                 "general question; never include the user's personal values or identifiers.",
                 _schema({"query": {"type": "string", "minLength": 3, "maxLength": 200}}, ["query"]),
                 False, (), "knowledge_rag_answers", _h_evidence, "evidence"),
        ToolSpec("get_assessment_availability", "Assessment availability",
                 "Whether a clinical assessment (Vital Score, risk insights, preventive program matching, WHO "
                 "cardiovascular risk estimate) is available in this deployment.",
                 _schema({"assessment": {"type": "string", "enum": sorted(ASSESSMENTS)}}, ["assessment"]),
                 False, (), "vita_personalization", _h_assessment, "assessment"),
        ToolSpec("get_missing_information", "Missing information",
                 "Which parts of the user's health profile and records are not recorded.",
                 _schema(), True, ("health_data_storage",), "vita_personalization", _h_missing, "profile"),
    ]
    assert all(k in KINDS for k in kinds)
    return {t.name: t for t in specs}


_REG: dict[str, ToolSpec] | None = None


def registry() -> dict[str, ToolSpec]:
    global _REG
    if _REG is None:
        _REG = _registry()
    return _REG


def personal_tools() -> frozenset[str]:
    return frozenset(n for n, t in registry().items() if t.personal)


def general_tools() -> frozenset[str]:
    return frozenset(n for n, t in registry().items() if not t.personal)


# ------------------------------------------------------------------------------------------- authorization
def authorize(ctx: ToolContext, spec: ToolSpec) -> str | None:
    """None when the call may run; otherwise the refusal reason. Never decided by a model."""
    from ..assurance.gates import release_problem
    if spec.personal:
        from .service import personal_permission
        why = personal_permission(ctx.s, ctx.cfg, ctx.user_id, ctx.use_personal)
        if why:
            return why
        for p in spec.consents:
            if not consent.has_consent(ctx.s, ctx.user_id, p):
                return f"consent_missing:{p}"
    gate = release_problem(ctx.s, ctx.cfg, spec.capability)
    return f"release_gate:{gate}" if gate else None


def execute(ctx: ToolContext, name: str, args: Any, *, call_id: str, allowed: frozenset[str] | set[str],
            max_calls: int) -> ToolResult:
    spec = registry().get(name)
    started = time.perf_counter()

    def done(status: str, reason: str | None = None, **kw) -> ToolResult:
        r = ToolResult(tool=name, call_id=call_id, status=status, reason=reason,
                       title=spec.title if spec else name, personal=bool(spec and spec.personal),
                       group=spec.group if spec else "", **kw)
        r.duration_ms = int((time.perf_counter() - started) * 1000)
        n_items = len(r.items) + len(r.evidence)
        try:
            audit.record("vita.tool.call", "success" if status in ("ok", "no_data") else "denied"
                         if status in ("refused", "not_allowed", "invalid_arguments", "unknown_tool",
                                       "limit_exceeded") else "failure",
                         actor_user_id=ctx.user_id, target_type="vita_tool", target_id=name[:64],
                         details={"scope": ctx.origin, "status": status, "reason": (reason or "")[:80],
                                  "count": n_items})
        except Exception:  # noqa: BLE001 - audit failure is logged by audit.record; the answer must not fail open
            r.status, r.reason, r.items, r.evidence = "error", "audit_failed", [], []
        return r

    if spec is None:
        return done("unknown_tool", "unknown_tool")
    if name not in allowed:
        return done("not_allowed", "tool_not_in_allowlist_for_this_turn")
    ctx.calls += 1
    if ctx.calls > max_calls:
        return done("limit_exceeded", "tool_call_limit")
    if ctx.deadline is not None and time.monotonic() > ctx.deadline:
        return done("timeout", "turn_time_budget_exhausted")
    try:
        clean = validate_args(spec.input_schema, args)
    except ArgumentError as exc:
        return done("invalid_arguments", str(exc)[:120])
    why = authorize(ctx, spec)
    if why:
        return done("refused", why)
    try:
        out = spec.handler(ctx, clean)
    except Exception as exc:  # noqa: BLE001 - a tool failure is reported, never invented around
        log.warning("VITA tool %s failed (%s)", name, type(exc).__name__)
        return done("error", "tool_failed")
    if ctx.deadline is not None and time.monotonic() > ctx.deadline:
        return done("timeout", "tool_exceeded_time_budget")
    return done(out.get("status", "ok"), out.get("reason"), items=out.get("items", []),
                missing=out.get("missing", []), notices=[n for n in out.get("notices", []) if n],
                evidence=out.get("evidence", []))


# ------------------------------------------------------------------------------------------- model views
_PRIVATE = {"record_ref", "chunk_id", "doc_key", "version", "page"}


def model_view(r: ToolResult) -> dict:
    """Minimum-necessary projection for a model: values with units, dates and provenance; no record ids."""
    def strip(d: dict) -> dict:
        return {k: v for k, v in d.items() if k not in _PRIVATE and v not in (None, [], {})}
    out = {"call_id": r.call_id, "tool": r.tool, "status": r.status}
    if r.reason:
        out["reason"] = r.reason
    if r.items:
        out["facts"] = [{"fact_id": f"{r.call_id}.{i}", **strip(it)} for i, it in enumerate(r.items, start=1)]
    if r.missing:
        out["missing"] = r.missing
    if r.evidence:
        out["evidence"] = [{"evidence_id": e["evidence_id"], **strip({k: v for k, v in e.items()
                                                                       if k not in ("evidence_id", "n")})}
                           for e in r.evidence]
    if r.notices:
        out["notices"] = r.notices
    return out


def tool_definitions(names: frozenset[str] | set[str]) -> list[dict]:
    """Provider-neutral tool definitions (name, description, closed JSON schema) for the allowed tools."""
    out = []
    for n in sorted(names):
        t = registry()[n]
        props = {k: {kk: vv for kk, vv in v.items() if kk != "default"} for k, v in t.input_schema["properties"]
                 .items()}
        out.append({"name": t.name, "description": t.description,
                    "parameters": {**t.input_schema, "properties": props}})
    return out


def catalogue_json(ctx: ToolContext) -> list[dict]:
    """For the interface: each tool and whether it is authorised for this user right now (no data is read)."""
    out = []
    for t in registry().values():
        why = authorize(ctx, t)
        out.append({"name": t.name, "title": t.title, "description": t.description, "personal": t.personal,
                    "group": t.group, "authorized": why is None, "reason": why, "capability": t.capability})
    return out
