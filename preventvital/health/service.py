"""
Personal health data service (PR 9).

* Every function takes the owner's user id and only ever reads or writes that user's rows.
* Consent: vital signs, lifestyle and goals need `health_tracking`; medical and family history need
  `medical_history_storage`. Both require `health_data_storage`. Withdrawal deletes what the purpose covered;
  account erasure deletes everything (handlers registered at the bottom).
* Corrections never overwrite: they create a new observation that supersedes the old one, which is kept (marked
  `superseded`) so the history of the value stays visible to the user. Deleting a measurement deletes the whole
  correction chain, its provenance and any calculation that used it.
* Nothing here classifies a value, scores lifestyle, infers a disease or describes a change as better or worse.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..consent import service as consent
from ..core.db import utcnow
from ..core.errors import ApiError
from ..privacy import ledger
from ..privacy.erasure import on_account_erasure
from . import calculations as calc
from . import catalogue as cat
from . import validation as v
from .models import (HealthCalculation, HealthCalculationInput, HealthFamilyHistory, HealthGoal, HealthGoalCheckin,
                     HealthHistoryEntry, HealthLifestyleRecord, HealthObservation, HealthProvenanceEvent)

TRACKING = "health_tracking"
HISTORY = "medical_history_storage"
REQUIRED = {TRACKING: ("health_data_storage", TRACKING), HISTORY: ("health_data_storage", HISTORY)}
MAX_IMPORT = 200

VERIFICATION_TEXT = {
    "self_reported": "Entered by you. Not independently verified.",
    "device_imported": "Imported from a device and confirmed by you. The device and the way it was used are not "
                       "verified by PreventVital.",
    "device_imported_pending": "Imported from a device. Waiting for your confirmation; not used anywhere until "
                               "you confirm it.",
    "clinician_recorded": "Recorded by a clinician.",
}
CHANGE_NOTE = ("This is the arithmetic difference between the first and the latest reading shown. It is not an "
               "assessment of whether anything improved or worsened.")
TREND_NOTE = ("Single readings vary with time of day, activity, position and the device used. PreventVital shows "
              "your numbers as recorded and does not label them normal, abnormal, good or bad.")
MISSING_NOTE = "Anything not recorded is unknown. It is never treated as normal or as a problem."


def require_consent(s: Session, user_id: str, purpose: str) -> None:
    missing = [p for p in REQUIRED[purpose] if not consent.has_consent(s, user_id, p)]
    if missing:
        raise ApiError(403, "consent_required", "Consent is required to store this information.",
                       missing_consents=missing)


def _now() -> datetime:
    return utcnow()


def _iso(dt) -> str | None:
    return dt.isoformat() if dt is not None else None


# ------------------------------------------------------------------------------------------- observations
def _event(s: Session, obs: HealthObservation, action: str, actor: str | None, channel: str,
           details: dict | None = None) -> None:
    s.add(HealthProvenanceEvent(user_id=obs.user_id, observation_id=obs.id, action=action, actor_user_id=actor,
                                channel=channel, details=details))


def _get_obs(s: Session, user_id: str, obs_id: str) -> HealthObservation:
    obs = s.scalar(select(HealthObservation).where(HealthObservation.id == obs_id,
                                                   HealthObservation.user_id == user_id))
    if obs is None:
        raise ApiError(404, "not_found", "Not found.")
    return obs


def owner_of(s: Session, model, obj_id: str) -> str | None:
    return s.scalar(select(model.user_id).where(model.id == obj_id))


def create_observation(s: Session, user_id: str, data: dict, *, channel: str = "web") -> HealthObservation:
    require_consent(s, user_id, TRACKING)
    if data.get("source_kind", "self_reported") != "self_reported":
        # A clinician-recorded value needs a verified clinician-patient relationship, which PreventVital does not
        # have yet [SPEC]. Device values come through the import endpoint.
        raise ApiError(400, "source_not_allowed", "Only self-reported measurements can be entered here.",
                       fields=["source_kind"])
    data = {k: val for k, val in data.items() if k != "source_kind"}
    parsed = v.observation(data, _now())
    obs = HealthObservation(user_id=user_id, kind=parsed["kind"], source_kind="self_reported",
                            confirmation="user_confirmed", measured_at=parsed["measured_at"], record=parsed["record"],
                            created_by=user_id)
    s.add(obs)
    s.flush()
    _event(s, obs, "created", user_id, channel)
    _after_change(s, user_id, {obs.kind})
    return obs


def import_device_readings(s: Session, user_id: str, payload: dict) -> list[HealthObservation]:
    """Readings exported from a home device or app. They wait for the user's confirmation."""
    require_consent(s, user_id, TRACKING)
    if set(payload) - {"device", "readings"}:
        raise ApiError(400, "unknown_fields", "Unknown import fields.", fields=sorted(set(payload) - {"device",
                                                                                                    "readings"}))
    dev = v.device(payload.get("device"))
    readings = payload.get("readings")
    if not isinstance(readings, list) or not 1 <= len(readings) <= MAX_IMPORT:
        raise v.bad(f"readings must be a list of 1 to {MAX_IMPORT} measurements.", "readings")
    now = _now()
    parsed = []
    for i, r in enumerate(readings):
        if not isinstance(r, dict):
            raise v.bad(f"Reading {i + 1} must be an object.", "readings")
        try:
            parsed.append(v.observation(r, now))
        except ApiError as exc:
            exc.extra["reading_index"] = i
            raise
    out = []
    for p in parsed:
        rec = dict(p["record"], device=dev)
        obs = HealthObservation(user_id=user_id, kind=p["kind"], source_kind="device_imported",
                                confirmation="pending_confirmation", measured_at=p["measured_at"], record=rec,
                                created_by=user_id)
        s.add(obs)
        s.flush()
        _event(s, obs, "imported", user_id, "device_import", {"device": dev})
        out.append(obs)
    return out


def confirm_observation(s: Session, user_id: str, obs_id: str) -> HealthObservation:
    require_consent(s, user_id, TRACKING)
    obs = _get_obs(s, user_id, obs_id)
    if obs.confirmation != "pending_confirmation":
        raise ApiError(409, "already_confirmed", "This measurement is already confirmed.")
    obs.confirmation = "user_confirmed"
    _event(s, obs, "confirmed", user_id, "web")
    _after_change(s, user_id, {obs.kind})
    return obs


def correct_observation(s: Session, user_id: str, obs_id: str, data: dict) -> HealthObservation:
    """A correction is a new measurement entered by the user; the original stays visible as superseded."""
    require_consent(s, user_id, TRACKING)
    old = _get_obs(s, user_id, obs_id)
    if old.status != "current":
        raise ApiError(409, "superseded", "This measurement was already corrected. Correct the latest version.")
    reason = v.text(data.get("reason"), "reason", 200)
    body = {k: val for k, val in data.items() if k != "reason"}
    body.setdefault("kind", old.kind)
    if body["kind"] != old.kind:
        raise v.bad("A correction cannot change the kind of measurement. Delete it and add a new one.", "kind")
    parsed = v.observation(body, _now())
    rec = dict(parsed["record"])
    if old.record.get("device"):
        rec["corrected_device_reading"] = old.record["device"]
    new = HealthObservation(user_id=user_id, kind=old.kind, source_kind="self_reported", confirmation="user_confirmed",
                            measured_at=parsed["measured_at"], record=rec, supersedes_id=old.id, created_by=user_id)
    old.status = "superseded"
    s.add(new)
    s.flush()
    _event(s, new, "corrected", user_id, "web", {"reason": reason, "supersedes": old.id,
                                                  "previous_source_kind": old.source_kind})
    _event(s, old, "superseded", user_id, "web", {"superseded_by": new.id})
    _after_change(s, user_id, {old.kind})
    return new


def _chain(s: Session, user_id: str, obs: HealthObservation) -> list[HealthObservation]:
    """Every version linked to `obs` by corrections, oldest first."""
    rows = {o.id: o for o in s.scalars(select(HealthObservation).where(HealthObservation.user_id == user_id,
                                                                       HealthObservation.kind == obs.kind))}
    by_prev = {o.supersedes_id: o for o in rows.values() if o.supersedes_id}
    head = obs
    while head.supersedes_id and head.supersedes_id in rows:
        head = rows[head.supersedes_id]
    out = [head]
    while out[-1].id in by_prev:
        out.append(by_prev[out[-1].id])
    return out


def delete_observation(s: Session, user_id: str, obs_id: str) -> int:
    require_consent(s, user_id, TRACKING)
    return _delete_chain(s, user_id, _get_obs(s, user_id, obs_id))


def _delete_chain(s: Session, user_id: str, obs: HealthObservation) -> int:
    kind, chain = obs.kind, _chain(s, user_id, obs)
    ids = [o.id for o in chain]
    _delete_calculations_using(s, user_id, ids)
    s.execute(delete(HealthProvenanceEvent).where(HealthProvenanceEvent.observation_id.in_(ids)))
    for o in reversed(chain):  # newest first, so no row is left pointing at a deleted one
        s.delete(o)
        s.flush()
    ledger.record_after_commit(s, "reading", ids)
    _after_change(s, user_id, {kind})
    return len(ids)


@ledger.after_restore("reading")
def _delete_again(s: Session, numbers: list[str]) -> int:
    n = 0
    while found := ledger.present(s, HealthObservation.id, numbers):
        n += _delete_chain(s, found[0].user_id, found[0])
    return n


def provenance(s: Session, user_id: str, obs_id: str) -> dict:
    obs = _get_obs(s, user_id, obs_id)
    chain = _chain(s, user_id, obs)
    ids = [o.id for o in chain]
    events = s.scalars(select(HealthProvenanceEvent).where(HealthProvenanceEvent.observation_id.in_(ids),
                                                           HealthProvenanceEvent.user_id == user_id)
                       .order_by(HealthProvenanceEvent.at, HealthProvenanceEvent.id))
    return {"versions": [observation_json(o) for o in chain],
            "events": [{"observation_id": e.observation_id, "action": e.action, "channel": e.channel,
                        "by": "you" if e.actor_user_id == user_id else "another account", "at": _iso(e.at),
                        "details": e.details} for e in events]}


def verification_label(o: HealthObservation) -> str:
    if o.source_kind == "device_imported" and o.confirmation != "user_confirmed":
        return VERIFICATION_TEXT["device_imported_pending"]
    return VERIFICATION_TEXT[o.source_kind]


def observation_json(o: HealthObservation) -> dict:
    r = o.record
    return {
        "id": o.id, "kind": o.kind, "label": cat.KINDS[o.kind].label, "measured_at": _iso(o.measured_at),
        "values": r["components"], "entered": r["entered"], "method": r.get("method"), "context": r.get("context"),
        "note": r.get("note"), "device": r.get("device"),
        "provenance": {"source_kind": o.source_kind, "confirmation": o.confirmation, "status": o.status,
                       "supersedes_id": o.supersedes_id, "recorded_at": _iso(o.created_at),
                       "independently_verified": o.source_kind == "clinician_recorded",
                       "verification": verification_label(o)},
    }


def list_observations(s: Session, user_id: str, *, kind: str | None = None, include_superseded: bool = False,
                      since: datetime | None = None, limit: int = 500) -> list[HealthObservation]:
    q = select(HealthObservation).where(HealthObservation.user_id == user_id)
    if kind:
        if kind not in cat.KINDS:
            raise v.bad("Unknown measurement kind.", "kind")
        q = q.where(HealthObservation.kind == kind)
    if not include_superseded:
        q = q.where(HealthObservation.status == "current")
    if since is not None:
        q = q.where(HealthObservation.measured_at >= since)
    return list(s.scalars(q.order_by(HealthObservation.measured_at.desc(), HealthObservation.id).limit(limit)))


# -------------------------------------------------------------------------------------------- calculations
def _delete_calculations_using(s: Session, user_id: str, obs_ids: list[str]) -> None:
    calc_ids = set(s.scalars(select(HealthCalculationInput.calculation_id)
                             .where(HealthCalculationInput.observation_id.in_(obs_ids),
                                    HealthCalculationInput.user_id == user_id)))
    if calc_ids:
        s.execute(delete(HealthCalculationInput).where(HealthCalculationInput.calculation_id.in_(calc_ids)))
        s.execute(delete(HealthCalculation).where(HealthCalculation.id.in_(calc_ids),
                                                  HealthCalculation.user_id == user_id))


def _usable(s: Session, user_id: str, kind: str) -> list[HealthObservation]:
    return list(s.scalars(select(HealthObservation).where(
        HealthObservation.user_id == user_id, HealthObservation.kind == kind, HealthObservation.status == "current",
        HealthObservation.confirmation == "user_confirmed")))


def recompute_bmi(s: Session, user_id: str) -> int:
    """Rebuild every BMI from current, confirmed weights and heights. Deterministic; returns the number stored."""
    old = list(s.scalars(select(HealthCalculation.id).where(HealthCalculation.user_id == user_id,
                                                            HealthCalculation.kind == "bmi")))
    if old:
        s.execute(delete(HealthCalculationInput).where(HealthCalculationInput.calculation_id.in_(old)))
        s.execute(delete(HealthCalculation).where(HealthCalculation.id.in_(old)))
    heights = [{"id": h.id, "measured_at": h.measured_at, "row": h} for h in _usable(s, user_id, "height")]
    n = 0
    now = _now()
    for w in _usable(s, user_id, "weight"):
        h = calc.pick_height(w.measured_at, heights)
        if h is None:
            continue
        hrow = h["row"]
        wv = Decimal(w.record["components"]["value"]["value"])
        hv = Decimal(hrow.record["components"]["value"]["value"])
        notes = list(calc.BMI_LIMITATIONS)
        gap = abs((w.measured_at - hrow.measured_at).days)
        methods = {w.record.get("method"), hrow.record.get("method")}
        rec = {
            "value": str(calc.bmi(wv, hv)), "unit": calc.BMI_UNIT, "formula": calc.BMI_FORMULA,
            "formula_version": calc.BMI_FORMULA_VERSION,
            "inputs": [{"observation_id": w.id, "kind": "weight", "value": str(wv), "unit": "kg",
                        "measured_at": _iso(w.measured_at), "source_kind": w.source_kind},
                       {"observation_id": hrow.id, "kind": "height", "value": str(hv), "unit": "cm",
                        "measured_at": _iso(hrow.measured_at), "source_kind": hrow.source_kind}],
            "days_between_inputs": gap,
            "uses_self_estimate": "self_estimate" in methods,
            "limitations": notes, "interpretation": None,
        }
        c = HealthCalculation(user_id=user_id, kind="bmi", formula_version=calc.BMI_FORMULA_VERSION, record=rec,
                              calculated_at=now)
        s.add(c)
        s.flush()
        s.add_all([HealthCalculationInput(user_id=user_id, calculation_id=c.id, observation_id=w.id),
                   HealthCalculationInput(user_id=user_id, calculation_id=c.id, observation_id=hrow.id)])
        n += 1
    s.flush()
    return n


def _after_change(s: Session, user_id: str, kinds: set[str]) -> None:
    s.flush()
    if kinds & {"height", "weight"}:
        recompute_bmi(s, user_id)


def calculations(s: Session, user_id: str) -> list[dict]:
    rows = s.scalars(select(HealthCalculation).where(HealthCalculation.user_id == user_id)
                     .order_by(HealthCalculation.id))
    out = [{"id": c.id, "kind": c.kind, "formula_version": c.formula_version, "calculated_at": _iso(c.calculated_at),
            **c.record} for c in rows]
    return sorted(out, key=lambda c: c["inputs"][0]["measured_at"], reverse=True)


# ---------------------------------------------------------------------------------------------------- trends
def _q(d: Decimal, places: int) -> str:
    return str(d.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def summarize(points: list[tuple[datetime, Decimal]], places: int) -> dict | None:
    """Descriptive statistics of one series (oldest first). No judgement, only arithmetic."""
    if not points:
        return None
    vals = [p[1] for p in points]
    first, last = points[0], points[-1]
    out = {"count": len(points), "first": {"value": str(first[1]), "at": _iso(first[0])},
           "latest": {"value": str(last[1]), "at": _iso(last[0])}, "min": str(min(vals)), "max": str(max(vals)),
           "mean": _q(sum(vals) / len(vals), places + 1)}
    if len(points) > 1:
        out["difference_latest_minus_first"] = str(last[1] - first[1])
        out["difference_note"] = CHANGE_NOTE
    return out


def trends(s: Session, user_id: str, kind: str, days: int | None, source: str | None = None) -> dict:
    if kind not in cat.KINDS:
        raise v.bad("Unknown measurement kind.", "kind")
    k = cat.KINDS[kind]
    since = _now() - timedelta(days=days) if days else None
    rows = [o for o in list_observations(s, user_id, kind=kind, since=since, limit=5000)
            if o.confirmation == "user_confirmed"]
    rows.sort(key=lambda o: (o.measured_at, o.id))
    sources = defaultdict(int)  # counted before the source filter, so the choices stay visible
    for o in rows:
        sources[o.source_kind] += 1
    if source:
        rows = [o for o in rows if o.source_kind == source]
    series = {}
    for comp in k.components:
        pts = [(o.measured_at, Decimal(o.record["components"][comp.key]["value"])) for o in rows]
        series[comp.key] = {"label": comp.label, "unit": comp.canonical_unit, "summary": summarize(pts, comp.places)}
    return {
        "kind": kind, "label": k.label, "window_days": days, "source": source,
        "points": [{"id": o.id, "measured_at": _iso(o.measured_at),
                    "values": {c: o.record["components"][c]["value"] for c in o.record["components"]},
                    "source_kind": o.source_kind, "method": o.record.get("method")} for o in rows],
        "series": series, "sources": dict(sources), "note": TREND_NOTE,
        "missing": None if rows else "No confirmed readings in this period. " + MISSING_NOTE,
    }


# ------------------------------------------------------------------------------------------------- lifestyle
def lifestyle_json(r: HealthLifestyleRecord) -> dict:
    return {"id": r.id, "domain": r.domain, "recorded_for": r.recorded_for.isoformat(), "answers": r.record["answers"],
            "reported_by": "you", "created_at": _iso(r.created_at), "updated_at": _iso(r.updated_at)}


def add_lifestyle(s: Session, user_id: str, data: dict) -> HealthLifestyleRecord:
    require_consent(s, user_id, TRACKING)
    p = v.lifestyle(data, _now().date())
    r = HealthLifestyleRecord(user_id=user_id, domain=p["domain"], recorded_for=p["recorded_for"],
                              record={"answers": p["answers"], "catalogue_version": cat.CATALOGUE_VERSION})
    s.add(r)
    s.flush()
    return r


def _get(s: Session, model, user_id: str, obj_id: str):
    obj = s.scalar(select(model).where(model.id == obj_id, model.user_id == user_id))
    if obj is None:
        raise ApiError(404, "not_found", "Not found.")
    return obj


def update_lifestyle(s: Session, user_id: str, rec_id: str, data: dict) -> HealthLifestyleRecord:
    require_consent(s, user_id, TRACKING)
    r = _get(s, HealthLifestyleRecord, user_id, rec_id)
    p = v.lifestyle({"domain": r.domain, **data}, _now().date())
    r.recorded_for, r.record, r.updated_at = p["recorded_for"], {"answers": p["answers"],
                                                                 "catalogue_version": cat.CATALOGUE_VERSION}, _now()
    return r


def list_lifestyle(s: Session, user_id: str, domain: str | None = None) -> list[HealthLifestyleRecord]:
    q = select(HealthLifestyleRecord).where(HealthLifestyleRecord.user_id == user_id)
    if domain:
        if domain not in cat.LIFESTYLE:
            raise v.bad("Unknown lifestyle domain.", "domain")
        q = q.where(HealthLifestyleRecord.domain == domain)
    order = (HealthLifestyleRecord.recorded_for.desc(), HealthLifestyleRecord.created_at.desc())
    return list(s.scalars(q.order_by(*order)))


# ---------------------------------------------------------------------------------- medical / family history
def history_json(h: HealthHistoryEntry) -> dict:
    return {"id": h.id, "category": h.category, **h.record, "label": cat.HISTORY_LABEL, "reported_by": "you",
            "verified": False, "created_at": _iso(h.created_at), "updated_at": _iso(h.updated_at)}


def add_history(s: Session, user_id: str, data: dict) -> HealthHistoryEntry:
    require_consent(s, user_id, HISTORY)
    p = v.history(data)
    existing = list(s.scalars(select(HealthHistoryEntry).where(HealthHistoryEntry.user_id == user_id,
                                                               HealthHistoryEntry.category == p["category"])))
    if p["record"].get("none_reported"):
        if any(not e.record.get("none_reported") for e in existing):
            raise ApiError(409, "entries_exist", "Delete the entries in this category before reporting none.")
        if existing:
            return existing[0]
    else:  # a real entry replaces an earlier "none to report" for the same category
        for e in existing:
            if e.record.get("none_reported"):
                s.delete(e)
    h = HealthHistoryEntry(user_id=user_id, category=p["category"], record=p["record"])
    s.add(h)
    s.flush()
    return h


def update_history(s: Session, user_id: str, entry_id: str, data: dict) -> HealthHistoryEntry:
    require_consent(s, user_id, HISTORY)
    h = _get(s, HealthHistoryEntry, user_id, entry_id)
    if h.record.get("none_reported"):
        raise ApiError(409, "none_reported", "Delete this 'none to report' answer and add an entry instead.")
    p = v.history({"category": h.category, "details": data.get("details")})
    h.record, h.updated_at = p["record"], _now()
    return h


def list_history(s: Session, user_id: str) -> list[HealthHistoryEntry]:
    return list(s.scalars(select(HealthHistoryEntry).where(HealthHistoryEntry.user_id == user_id)
                          .order_by(HealthHistoryEntry.category, HealthHistoryEntry.created_at)))


def family_json(f: HealthFamilyHistory) -> dict:
    return {"id": f.id, "entry_type": f.entry_type, **f.record, "reported_by": "you", "verified": False,
            "premature_definition_applied": False, "created_at": _iso(f.created_at), "updated_at": _iso(f.updated_at)}


def add_family(s: Session, user_id: str, data: dict) -> HealthFamilyHistory:
    require_consent(s, user_id, HISTORY)
    p = v.family(data)
    if p["entry_type"] == "premature_cvd_answer":  # one current answer; a new answer replaces it
        prev = s.scalar(select(HealthFamilyHistory).where(HealthFamilyHistory.user_id == user_id,
                                                          HealthFamilyHistory.entry_type == "premature_cvd_answer"))
        if prev is not None:
            prev.record, prev.updated_at = p["record"], _now()
            return prev
    f = HealthFamilyHistory(user_id=user_id, entry_type=p["entry_type"], record=p["record"])
    s.add(f)
    s.flush()
    return f


def update_family(s: Session, user_id: str, entry_id: str, data: dict) -> HealthFamilyHistory:
    require_consent(s, user_id, HISTORY)
    f = _get(s, HealthFamilyHistory, user_id, entry_id)
    p = v.family({"entry_type": f.entry_type, **data})
    f.record, f.updated_at = p["record"], _now()
    return f


def list_family(s: Session, user_id: str) -> list[HealthFamilyHistory]:
    return list(s.scalars(select(HealthFamilyHistory).where(HealthFamilyHistory.user_id == user_id)
                          .order_by(HealthFamilyHistory.entry_type, HealthFamilyHistory.created_at)))


def delete_owned(s: Session, model, user_id: str, obj_id: str, purpose: str) -> None:
    require_consent(s, user_id, purpose)
    s.delete(_get(s, model, user_id, obj_id))
    ledger.record_after_commit(s, OWNED[model], [obj_id])


OWNED = {HealthLifestyleRecord: "lifestyle", HealthGoal: "goal", HealthHistoryEntry: "history",
         HealthFamilyHistory: "family"}
for _model, _kind in OWNED.items():
    ledger.simple(_kind, _model)


# ----------------------------------------------------------------------------------------------------- goals
def add_goal(s: Session, user_id: str, data: dict) -> HealthGoal:
    require_consent(s, user_id, TRACKING)
    p = v.goal(data, _now().date())
    status = p.pop("status", "active")
    g = HealthGoal(user_id=user_id, status=status, record={**p, "set_by": "you"})
    s.add(g)
    s.flush()
    return g


def update_goal(s: Session, user_id: str, goal_id: str, data: dict) -> HealthGoal:
    require_consent(s, user_id, TRACKING)
    g = _get(s, HealthGoal, user_id, goal_id)
    p = v.goal(data, _now().date(), partial=True)
    if "status" in p:
        g.status = p.pop("status")
    rec = dict(g.record)
    rec.update(p)
    rec = {k: val for k, val in rec.items() if val is not None}
    g.record, g.updated_at = rec, _now()
    return g


def add_checkin(s: Session, user_id: str, goal_id: str, data: dict) -> HealthGoalCheckin:
    require_consent(s, user_id, TRACKING)
    g = _get(s, HealthGoal, user_id, goal_id)
    c = HealthGoalCheckin(user_id=user_id, goal_id=g.id, record=v.checkin(data))
    s.add(c)
    s.flush()
    return c


def _latest_metric(s: Session, user_id: str, metric: str) -> tuple[str | None, str | None]:
    """Latest value of a goal metric from the user's own records (value, date) or (None, None)."""
    if metric in cat.KINDS:
        rows = [o for o in list_observations(s, user_id, kind=metric, limit=1) if o.confirmation == "user_confirmed"]
        if not rows:
            rows = [o for o in list_observations(s, user_id, kind=metric, limit=50)
                    if o.confirmation == "user_confirmed"][:1]
        return (rows[0].record["components"]["value"]["value"], _iso(rows[0].measured_at)) if rows else (None, None)
    if metric == "readings_per_week":
        since = _now() - timedelta(days=7)
        n = len([o for o in list_observations(s, user_id, since=since) if o.confirmation == "user_confirmed"])
        return str(n), _iso(_now())
    domain = cat.GOAL_METRICS[metric][0]
    key = "duration_hours" if metric == "sleep_duration_hours" else metric
    for r in list_lifestyle(s, user_id, domain):
        if key in r.record["answers"]:
            return str(r.record["answers"][key]), r.recorded_for.isoformat()
    return None, None


def goal_json(s: Session, g: HealthGoal, *, with_checkins: bool = True) -> dict:
    rec = g.record
    out = {"id": g.id, "status": g.status, **rec, "created_at": _iso(g.created_at), "updated_at": _iso(g.updated_at)}
    if rec.get("metric"):
        latest, at = _latest_metric(s, g.user_id, rec["metric"])
        progress = {"latest_value": latest, "latest_at": at, "target_value": rec["target_value"],
                    "direction": rec["direction"], "unit": rec["unit"],
                    "note": "Compared with the target you set. Reaching a target you set is not a medical assessment."}
        if latest is None:
            progress["status"] = "no_data"
            progress["missing"] = "No recorded value for this goal yet. " + MISSING_NOTE
        else:
            gap = Decimal(rec["target_value"]) - Decimal(latest)
            reached = gap <= 0 if rec["direction"] == "at_least" else gap >= 0
            progress["status"] = "target_reached" if reached else "target_not_reached"
            progress["remaining"] = "0" if reached else str(abs(gap))
        out["progress"] = progress
    if with_checkins:
        rows = s.scalars(select(HealthGoalCheckin).where(HealthGoalCheckin.goal_id == g.id,
                                                         HealthGoalCheckin.user_id == g.user_id)
                         .order_by(HealthGoalCheckin.at.desc()))
        out["checkins"] = [{"id": c.id, "at": _iso(c.at), **c.record} for c in rows]
    return out


def list_goals(s: Session, user_id: str) -> list[HealthGoal]:
    return list(s.scalars(select(HealthGoal).where(HealthGoal.user_id == user_id).order_by(HealthGoal.created_at)))


# ----------------------------------------------------------------------------------------------- completeness
def _changed(rows) -> str | None:
    """When the newest of these entries was last written, so that a page can say how old a part of the record is."""
    return _iso(max((r.updated_at for r in rows), default=None))


def completeness(s: Session, user_id: str) -> dict:
    """Which parts of the profile have been recorded. This is about the record, not about health."""
    now = _now()
    tracking = all(consent.has_consent(s, user_id, p) for p in REQUIRED[TRACKING])
    history_ok = all(consent.has_consent(s, user_id, p) for p in REQUIRED[HISTORY])
    items = []
    if tracking:
        latest: dict[str, HealthObservation] = {}
        pending = defaultdict(int)
        for o in list_observations(s, user_id, limit=5000):
            if o.confirmation != "user_confirmed":
                pending[o.kind] += 1
                continue
            if o.kind not in latest or o.measured_at > latest[o.kind].measured_at:
                latest[o.kind] = o
        for k in cat.KINDS.values():
            o = latest.get(k.key)
            items.append({"section": "vital_signs", "item": k.key, "label": k.label,
                          "state": "recorded" if o else "not_recorded",
                          "last_recorded": _iso(o.measured_at) if o else None,
                          "days_since_last": (now - o.measured_at).days if o else None,
                          "pending_confirmation": pending.get(k.key, 0)})
        domains = {}
        for r in list_lifestyle(s, user_id):
            domains.setdefault(r.domain, r)
        for d in cat.LIFESTYLE:
            r = domains.get(d)
            items.append({"section": "lifestyle", "item": d, "label": d.replace("_", " ").capitalize(),
                          "state": "recorded" if r else "not_recorded",
                          "last_recorded": r.recorded_for.isoformat() if r else None})
        goals = list_goals(s, user_id)
        n_goals = len(goals)
        items.append({"section": "goals", "item": "goals", "label": "Health goals",
                      "state": "recorded" if n_goals else "not_recorded", "count": n_goals,
                      "last_recorded": _changed(goals)})
    if history_ok:
        by_cat = defaultdict(list)
        for h in list_history(s, user_id):
            by_cat[h.category].append(h)
        for c in cat.HISTORY:
            rows = by_cat.get(c, [])
            state = ("not_answered" if not rows else "none_reported" if rows[0].record.get("none_reported")
                     else "recorded")
            items.append({"section": "medical_history", "item": c, "label": c.replace("_", " ").capitalize(),
                          "state": state, "count": 0 if state != "recorded" else len(rows),
                          "last_recorded": _changed(rows)})
        fam = list_family(s, user_id)
        items.append({"section": "family_history", "item": "relatives", "label": "Family history",
                      "state": "recorded" if any(f.entry_type == "relative_condition" for f in fam)
                      else "not_answered", "last_recorded": _changed([f for f in fam if f.entry_type == "relative_condition"])})
        ans = next((f.record["answer"] for f in fam if f.entry_type == "premature_cvd_answer"), None)
        items.append({"section": "family_history", "item": "premature_cvd_answer",
                      "label": "Heart disease or stroke at a young age in a parent, brother or sister",
                      "state": "answered" if ans else "not_answered", "answer": ans,
                      "last_recorded": _changed([f for f in fam if f.entry_type == "premature_cvd_answer"])})
    recorded = [i for i in items if i["state"] in ("recorded", "none_reported", "answered")]
    return {
        "consents": {"health_tracking": tracking, "medical_history_storage": history_ok},
        "items": items, "recorded_count": len(recorded), "item_count": len(items),
        "note": "This shows what has been recorded, not how healthy you are. " + MISSING_NOTE,
    }


# ---------------------------------------------------------------------------------------------------- erasure
def _nonzero(d: dict) -> dict:
    return {k: n for k, n in d.items() if n}


def erase_tracking(s: Session, user_id: str) -> dict:
    out = {}
    s.execute(delete(HealthCalculationInput).where(HealthCalculationInput.user_id == user_id))
    out["health_calculations"] = s.execute(delete(HealthCalculation).where(
        HealthCalculation.user_id == user_id)).rowcount
    s.execute(delete(HealthProvenanceEvent).where(HealthProvenanceEvent.user_id == user_id))
    s.execute(HealthObservation.__table__.update().where(HealthObservation.user_id == user_id)
              .values(supersedes_id=None))
    out["health_observations"] = s.execute(delete(HealthObservation).where(
        HealthObservation.user_id == user_id)).rowcount
    out["health_lifestyle_records"] = s.execute(delete(HealthLifestyleRecord).where(
        HealthLifestyleRecord.user_id == user_id)).rowcount
    s.execute(delete(HealthGoalCheckin).where(HealthGoalCheckin.user_id == user_id))
    out["health_goals"] = s.execute(delete(HealthGoal).where(HealthGoal.user_id == user_id)).rowcount
    return _nonzero(out)


def erase_history(s: Session, user_id: str) -> dict:
    return _nonzero({
        "health_history_entries": s.execute(delete(HealthHistoryEntry).where(
            HealthHistoryEntry.user_id == user_id)).rowcount,
        "health_family_history": s.execute(delete(HealthFamilyHistory).where(
            HealthFamilyHistory.user_id == user_id)).rowcount,
    })


def erase_all(s: Session, user_id: str) -> dict:
    return {**erase_tracking(s, user_id), **erase_history(s, user_id)}


consent.on_withdraw(TRACKING)(erase_tracking)
consent.on_withdraw(HISTORY)(erase_history)
consent.on_withdraw("health_data_storage")(erase_all)  # also covers data left by an earlier notice version
on_account_erasure(erase_all)
