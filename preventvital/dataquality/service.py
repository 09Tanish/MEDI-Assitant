"""Data-quality service: owner-scoped views, review decisions, post-confirmation amendments (DQ-06, 07, 11).

Rules:
  * Every read is filtered by the owner's user id; another user's record reads as "not found" (no existence leak).
  * Lab consents (health_data_storage + lab_report_processing) are required for laboratory data; health tracking
    consent for vital signs. Without them the corresponding section is `not_authorized`, never empty-and-normal.
  * Nothing is deleted or merged by detection. Decisions and amendments are appended, never rewritten.
  * Amending a confirmed result keeps the raw extraction untouched, stores the confirmed snapshot before and after,
    and supersedes every derived output that read the result (interpretation, Vital Score, risk, programs) and
    invalidates program-enrollment evidence from them, so nothing stale stays current.
  * No health values are written to logs or audit events: ids, counts, field names and codes only.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
from datetime import date

from flask import current_app
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..consent import service as consent
from ..core import audit
from ..core.db import utcnow
from ..core.errors import ApiError
from ..labs import service as labs
from ..labs.catalogue import get_catalogue
from ..labs.models import LabObservation, LabReport, LabRevision
from ..labs.normalize import blocking, normalize
from ..labs.schemas import ConfirmedObservation, RawObservation
from ..privacy.erasure import on_account_erasure
from . import detection as D
from . import model as M
from . import units as U
from .models import DataQualityDecision, DataQualityReviewItem, LabAmendment

log = logging.getLogger(__name__)
SERVICE_VERSION = "dq-service-1.0.0"
LAB_CONSENTS = ("health_data_storage", "lab_report_processing")
AMENDABLE = ("value", "unit", "test_id", "sample_date", "reference_range_text")
DECISION_KINDS = {
    "duplicate_upload": ("confirmed_duplicate", "distinct_measurements"),
    "duplicate_candidate": ("confirmed_duplicate", "distinct_measurements"),
    "conflict": ("distinct_measurements", "conflict_kept_with_exclusion"),
}


# --------------------------------------------------------------------------------------------- helpers
def _key() -> bytes:
    return hashlib.sha256(b"preventvital-data-quality:" + str(current_app.secret_key).encode()).digest()


def fingerprint(group: dict) -> str:
    msg = (group["kind"] + "|" + ",".join(sorted(group["observation_ids"]))).encode()
    return hmac.new(_key(), msg, hashlib.sha256).hexdigest()


def lab_consented(s: Session, user_id: str) -> bool:
    return all(consent.has_consent(s, user_id, p) for p in LAB_CONSENTS)


def _amendments(s: Session, user_id: str) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for a in s.scalars(select(LabAmendment).where(LabAmendment.user_id == user_id)
                       .order_by(LabAmendment.observation_id, LabAmendment.sequence)):
        out.setdefault(a.observation_id, []).append(
            {"sequence": a.sequence, "fields": (a.record or {}).get("fields") or [],
             "created_at": a.created_at.isoformat()})
    return out


def _revisions(s: Session, user_id: str) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for r in s.scalars(select(LabRevision).where(LabRevision.user_id == user_id).order_by(LabRevision.sequence)):
        out.setdefault(r.report_id, []).append({"sequence": r.sequence, "kind": r.kind,
                                                "observation_id": r.observation_id, "changes": r.changes,
                                                "created_at": r.created_at.isoformat()})
    return out


def lab_views(s: Session, user_id: str, *, confirmed_only: bool = False) -> tuple[list[dict], dict[str, str | None]]:
    """Data-quality views of the user's lab observations (deleted reports excluded) and report content HMACs."""
    q = (select(LabObservation, LabReport).join(LabReport, LabReport.id == LabObservation.report_id)
         .where(LabObservation.user_id == user_id, LabReport.user_id == user_id, LabReport.status != "deleted"))
    if confirmed_only:
        q = q.where(LabObservation.status == "confirmed", LabReport.status == "confirmed")
    amend, revs = _amendments(s, user_id), _revisions(s, user_id)
    views, hmacs = [], {}
    for obs, rep in s.execute(q):
        hmacs[rep.id] = rep.content_hmac
        views.append(M.lab_view(obs, rep, amendments=amend.get(obs.id), revisions=revs.get(rep.id)))
    return views, hmacs


def _decisions(s: Session, user_id: str) -> dict[str, dict]:
    """fingerprint -> latest decision {decision, kept_observation_id, sequence, at}."""
    items = {i.id: i for i in s.scalars(select(DataQualityReviewItem).where(DataQualityReviewItem.user_id == user_id))}
    latest: dict[str, dict] = {}
    for d in s.scalars(select(DataQualityDecision).where(DataQualityDecision.user_id == user_id)
                       .order_by(DataQualityDecision.item_id, DataQualityDecision.sequence)):
        it = items.get(d.item_id)
        if it is None:
            continue
        if d.decision == "reopened":
            latest.pop(it.fingerprint, None)
            continue
        latest[it.fingerprint] = {"decision": d.decision, "kept_observation_id": (d.record or {}).get("kept"),
                                  "sequence": d.sequence, "at": d.created_at.isoformat(), "item_id": it.id}
    return latest


def groups_and_exclusions(s: Session, user_id: str, views: list[dict] | None = None,
                          hmacs: dict | None = None) -> tuple[list[dict], dict[str, str]]:
    if views is None:
        views, hmacs = lab_views(s, user_id, confirmed_only=True)
    groups = D.detect(views, hmacs or {})
    decisions = _decisions(s, user_id)
    for g in groups:
        g["group_id"] = fingerprint(g)
        g["decision"] = decisions.get(g["group_id"])
        g["review_status"] = "resolved" if g["decision"] else "needs_review"
    return groups, D.effective_exclusions(groups, decisions, fingerprint)


# --------------------------------------------------------------------------------------------- review
def decide(s: Session, user_id: str, group_id: str, decision: str, *, kept_observation_id: str | None = None,
           reason: str | None = None) -> dict:
    """Append a review decision for a CURRENTLY detected group. Unknown or another user's group -> 404."""
    if not lab_consented(s, user_id):
        raise ApiError(403, "consent_required", "Consent to store health information and to process lab reports "
                       "is required.", missing_consents=list(LAB_CONSENTS))
    groups, _ = groups_and_exclusions(s, user_id)
    g = next((x for x in groups if hmac.compare_digest(x["group_id"], str(group_id or ""))), None)
    if g is None:
        raise ApiError(404, "not_found", "Not found.")
    allowed = DECISION_KINDS[g["kind"]] + ("reopened",)
    if decision not in allowed:
        raise ApiError(400, "invalid_decision", "This decision does not apply to this item.", allowed=list(allowed))
    needs_kept = decision in ("confirmed_duplicate", "conflict_kept_with_exclusion")
    if needs_kept and kept_observation_id not in g["observation_ids"]:
        raise ApiError(400, "invalid_field", "Choose which of the listed results to keep.",
                       fields=["kept_observation_id"])
    if reason is not None and len(reason) > 500:
        raise ApiError(400, "invalid_field", "The reason is too long.", fields=["reason"])
    item = s.scalar(select(DataQualityReviewItem).where(DataQualityReviewItem.user_id == user_id,
                                                        DataQualityReviewItem.fingerprint == g["group_id"]))
    if item is None:
        item = DataQualityReviewItem(user_id=user_id, kind=g["kind"], fingerprint=g["group_id"], status="open",
                                     record={"observation_ids": g["observation_ids"], "report_ids": g["report_ids"],
                                             "reasons": g["reasons"], "detector": D.DETECTOR_VERSION})
        s.add(item)
        try:
            s.flush()
        except IntegrityError as exc:   # Phase 20B: a simultaneous first decision created the item first (PostgreSQL)
            raise ApiError(409, "version_conflict", "This item changed while you were reviewing it. Reload and try "
                           "again.") from exc
    seq = (s.scalar(select(func.max(DataQualityDecision.sequence))
                    .where(DataQualityDecision.item_id == item.id)) or 0) + 1
    s.add(DataQualityDecision(user_id=user_id, item_id=item.id, sequence=seq, decision=decision,
                              actor_user_id=user_id, record={"kept": kept_observation_id if needs_kept else None,
                                                             "observation_ids": g["observation_ids"]},
                              reason=(reason or "").strip() or None))
    item.status = "open" if decision == "reopened" else "resolved"
    item.resolved_at = None if decision == "reopened" else utcnow()
    _invalidate(s, user_id, set(g["observation_ids"]))
    try:
        s.flush()
    except IntegrityError as exc:
        raise ApiError(409, "version_conflict", "This item changed while you were reviewing it. Reload and try "
                       "again.") from exc
    labs.after_commit(s, lambda: audit.record("dq.review.decide", actor_user_id=user_id,
                                              target_type="dq_review_item", target_id=item.id,
                                              details={"decision": decision, "kind": g["kind"], "sequence": seq}))
    return {"group_id": g["group_id"], "decision": decision, "sequence": seq, "status": item.status}


# --------------------------------------------------------------------------------------------- amendments
def _owned_confirmed(s: Session, user_id: str, observation_id: str) -> tuple[LabObservation, LabReport]:
    row = s.execute(select(LabObservation, LabReport).join(LabReport, LabReport.id == LabObservation.report_id)
                    .where(LabObservation.id == str(observation_id)[:32], LabObservation.user_id == user_id,
                           LabReport.user_id == user_id)).first()
    if row is None:
        raise ApiError(404, "not_found", "Not found.")
    obs, rep = row
    if obs.status != "confirmed" or rep.status != "confirmed":
        raise ApiError(409, "invalid_state", "Only confirmed results can be amended here; correct unconfirmed "
                       "results on the report review page.")
    return obs, rep


def amendment_version(s: Session, observation_id: str) -> int:
    return s.scalar(select(func.max(LabAmendment.sequence)).where(LabAmendment.observation_id == observation_id)) or 0


def amend(s: Session, user_id: str, observation_id: str, data: dict) -> dict:
    """Correct a CONFIRMED result. Requires `reason` and `expected_version` (optimistic concurrency)."""
    if not lab_consented(s, user_id):
        raise ApiError(403, "consent_required", "Consent to store health information and to process lab reports "
                       "is required.", missing_consents=list(LAB_CONSENTS))
    if not isinstance(data, dict):
        raise ApiError(400, "invalid_request", "Send a JSON object.")
    unknown = sorted(set(data) - set(AMENDABLE) - {"reason", "expected_version"})
    if unknown:
        raise ApiError(400, "invalid_field", "Unknown fields.", fields=unknown)
    reason = data.get("reason")
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 500:
        raise ApiError(400, "invalid_field", "Give a short reason for the correction (up to 500 characters).",
                       fields=["reason"])
    expected = data.get("expected_version")
    if not isinstance(expected, int) or isinstance(expected, bool) or expected < 0:
        raise ApiError(400, "invalid_field", "expected_version is required.", fields=["expected_version"])
    fields = [f for f in AMENDABLE if f in data]
    if not fields:
        raise ApiError(400, "no_changes", "Provide at least one field to correct.")
    for f in fields:
        if not isinstance(data[f], str) or len(data[f]) > 120:
            raise ApiError(400, "invalid_field", "Each corrected field must be text.", fields=[f])
    obs, rep = _owned_confirmed(s, user_id, observation_id)
    current_version = amendment_version(s, obs.id)
    if expected != current_version:
        raise ApiError(409, "version_conflict", "This result was changed after you opened it. Reload and try again.",
                       current_version=current_version)
    before = dict(obs.confirmed or {})
    new = {"value": before.get("value") if before.get("comparator") is None
           else f"{before['comparator']}{before.get('value')}",
           "unit": before.get("unit"), "test_id": before.get("test_id"), "sample_date": before.get("sample_date"),
           "reference_range_text": before.get("reference_range_text")}
    changes = {}
    for f in fields:
        v = data[f].strip() or None
        if v != new.get(f):
            changes[f] = {"from": new.get(f), "to": v}
            new[f] = v
    if not changes:
        raise ApiError(400, "no_changes", "The submitted values are the same as the current ones.")
    if not new["value"]:
        raise ApiError(400, "invalid_field", "The value cannot be empty.", fields=["value"])
    if new["test_id"] is not None and new["test_id"] not in get_catalogue().tests:
        raise ApiError(400, "unknown_test", "Unknown catalogue test id.", fields=["test_id"])
    if new["unit"] and U.get_registry().resolve(new["unit"]) is None and get_catalogue().resolve_unit(new["unit"]) \
            is None:
        raise ApiError(400, "unsupported_unit", "This unit is not supported; no unit is guessed.", fields=["unit"])
    try:
        sample = date.fromisoformat(new["sample_date"]) if new["sample_date"] else None
    except ValueError as exc:
        raise ApiError(400, "invalid_field", "Use the date format YYYY-MM-DD.", fields=["sample_date"]) from exc
    if sample is None or sample > date.today():
        raise ApiError(400, "invalid_field", "A sample date that is not in the future is required.",
                       fields=["sample_date"])
    raw = obs.raw or {}
    printed = before.get("test_name") or raw.get("printed_name") or "result"
    candidate = RawObservation(printed_name=printed[:200], value_text=new["value"], unit_text=new["unit"],
                               reference_range_text=new["reference_range_text"], flag_text=raw.get("flag_text"),
                               page=raw.get("page") or 1, source=raw.get("source") or "pdf_text",
                               source_text=(raw.get("source_text") or "")[:400],
                               line_confidence=1.0)
    res = normalize(candidate, test_override=new["test_id"]) if new["test_id"] else normalize(candidate)
    problems = [w for w in blocking(res.warnings) if w != "low_confidence"]
    if problems:
        raise ApiError(409, "unresolved_warnings", "The corrected result cannot be used as entered.",
                       warnings=problems)
    n = res.normalized
    scorable = bool(n.test_id and n.canonical_value is not None and n.comparator is None)
    after = ConfirmedObservation(
        test_id=n.test_id, test_name=n.test_name or printed, loinc=n.loinc, value=n.value, comparator=n.comparator,
        unit=n.unit, reference_range_text=(new["reference_range_text"] or "").strip() or None,
        printed_flag=before.get("printed_flag"), canonical_value=n.canonical_value, canonical_unit=n.canonical_unit,
        sample_date=sample, scorable=scorable).model_dump(mode="json")
    invalidated = _invalidate(s, user_id, {obs.id})
    s.add(LabAmendment(user_id=user_id, report_id=rep.id, observation_id=obs.id, sequence=current_version + 1,
                       actor_user_id=user_id, reason=reason.strip(),
                       record={"before": before, "after": after, "fields": sorted(changes), "changes": changes,
                               "invalidated": invalidated, "service_version": SERVICE_VERSION}))
    try:
        s.flush()
    except IntegrityError as exc:  # a concurrent amendment took this sequence number
        raise ApiError(409, "version_conflict", "This result was changed at the same time. Reload and try "
                       "again.") from exc
    obs.confirmed, obs.scorable = after, scorable
    labs.after_commit(s, lambda: audit.record("dq.observation.amend", actor_user_id=user_id,
                                              target_type="lab_observation", target_id=obs.id,
                                              details={"fields": sorted(changes), "version": current_version + 1,
                                                       "invalidated": {k: len(v) for k, v in invalidated.items()}}))
    return {"observation_id": obs.id, "version": current_version + 1, "fields": sorted(changes),
            "invalidated": {k: len(v) for k, v in invalidated.items()}}


def _invalidate(s: Session, user_id: str, observation_ids: set[str]) -> dict[str, list[str]]:
    """Supersede every CURRENT derived output that read these observations. History rows are kept (superseded)."""
    from ..interpretation.models import LabInterpretation
    from ..programs import service as programs
    from ..programs.models import ProgramEvaluation, ProgramEvaluationInput
    from ..risk.models import RiskEvaluation, RiskEvaluationInput
    from ..score.models import VitalScoreInput, VitalScoreSnapshot
    out: dict[str, list[str]] = {}
    ids = list(observation_ids)
    for name, model, link, fk in (
            ("vital_score_snapshots", VitalScoreSnapshot, VitalScoreInput, VitalScoreInput.snapshot_id),
            ("risk_evaluations", RiskEvaluation, RiskEvaluationInput, RiskEvaluationInput.evaluation_id),
            ("program_evaluations", ProgramEvaluation, ProgramEvaluationInput, ProgramEvaluationInput.evaluation_id)):
        derived = set(s.scalars(select(fk).where(link.user_id == user_id, link.observation_id.in_(ids)).distinct()))
        rows = s.scalars(select(model).where(model.user_id == user_id, model.id.in_(derived),
                                             model.status == "current")).all() if derived else []
        for r in rows:
            r.status = "superseded"
        out[name] = sorted(r.id for r in rows)
        if name == "program_evaluations" and derived:
            programs._invalidate_evidence(s, user_id, derived)
    interp = s.scalars(select(LabInterpretation).where(LabInterpretation.user_id == user_id,
                                                       LabInterpretation.observation_id.in_(ids),
                                                       LabInterpretation.status == "current")).all()
    for r in interp:
        r.status = "superseded"
    out["lab_interpretations"] = sorted(r.id for r in interp)
    return out


def observation_history(s: Session, user_id: str, observation_id: str) -> dict:
    """Original extraction, every pre-confirmation correction and every amendment (before/after), oldest first."""
    if not lab_consented(s, user_id):
        raise ApiError(403, "consent_required", "Consent is required.", missing_consents=list(LAB_CONSENTS))
    row = s.execute(select(LabObservation, LabReport).join(LabReport, LabReport.id == LabObservation.report_id)
                    .where(LabObservation.id == str(observation_id)[:32], LabObservation.user_id == user_id,
                           LabReport.user_id == user_id, LabReport.status != "deleted")).first()
    if row is None:
        raise ApiError(404, "not_found", "Not found.")
    obs, rep = row
    revs = [r for r in _revisions(s, user_id).get(rep.id, []) if r["observation_id"] in (None, obs.id)]
    amends = [{"version": a.sequence, "fields": (a.record or {}).get("fields"), "changes": (a.record or {})
               .get("changes"), "reason": a.reason, "at": a.created_at.isoformat(),
               "invalidated": {k: len(v) for k, v in ((a.record or {}).get("invalidated") or {}).items()}}
              for a in s.scalars(select(LabAmendment).where(LabAmendment.observation_id == obs.id,
                                                            LabAmendment.user_id == user_id)
                                 .order_by(LabAmendment.sequence))]
    view = M.lab_view(obs, rep, amendments=[{"sequence": a["version"], "fields": a["fields"],
                                             "created_at": a["at"]} for a in amends], revisions=revs)
    return {"observation_id": obs.id, "report_id": rep.id, "original": view["original"], "current": view["current"],
            "provenance": view["provenance"], "dates": view["dates"], "pre_confirmation_corrections": revs,
            "amendments": amends, "version": len(amends)}


# --------------------------------------------------------------------------------------------- erasure
@labs.on_report_deletion
def on_report_deleted(s: Session, report) -> None:
    """A deleted report takes its amendments and every review item that mentions any of its results with it."""
    s.execute(delete(LabAmendment).where(LabAmendment.report_id == report.id))
    for item in s.scalars(select(DataQualityReviewItem).where(DataQualityReviewItem.user_id == report.user_id)):
        if report.id in ((item.record or {}).get("report_ids") or []):
            s.execute(delete(DataQualityDecision).where(DataQualityDecision.item_id == item.id))
            s.delete(item)


def _erase_all(s: Session, user_id: str) -> dict:
    n = {
        "lab_amendments": s.execute(delete(LabAmendment).where(LabAmendment.user_id == user_id)).rowcount,
        "dq_review_decisions": s.execute(delete(DataQualityDecision)
                                         .where(DataQualityDecision.user_id == user_id)).rowcount,
        "dq_review_items": s.execute(delete(DataQualityReviewItem)
                                     .where(DataQualityReviewItem.user_id == user_id)).rowcount,
    }
    return {k: v for k, v in n.items() if v}


consent.on_withdraw("lab_report_processing")(_erase_all)
on_account_erasure(_erase_all)


# --------------------------------------------------------------------------------------------- summary (DQ-16)
def _health_section(s: Session, user_id: str) -> dict:
    from ..health import service as hsvc
    if not (consent.has_consent(s, user_id, "health_data_storage")
            and consent.has_consent(s, user_id, hsvc.TRACKING)):
        return {"status": "not_authorized", "missing": M.MISSING_TEXT["not_authorized"]}
    views = [v for o in hsvc.list_observations(s, user_id, limit=5000) for v in M.health_view(o)]
    by_source: dict[str, int] = {}
    for v in views:
        by_source[v["provenance"]["primary"]] = by_source.get(v["provenance"]["primary"], 0) + 1
    return {"status": "ok", "total": len(views),
            "confirmed": sum(v["confirmation"] == "confirmed" for v in views),
            "unconfirmed": sum(v["confirmation"] != "confirmed" for v in views),
            "unconfirmed_device_readings": sum(v["confirmation"] != "confirmed"
                                               and v["provenance"]["primary"] == M.DEVICE_IMPORTED for v in views),
            "by_provenance": dict(sorted(by_source.items())),
            "validation": _count(v["validation"]["status"] for v in views)}


def _count(values) -> dict:
    out: dict[str, int] = {}
    for v in values:
        out[v] = out.get(v, 0) + 1
    return dict(sorted(out.items()))


def summary(s: Session, user_id: str) -> dict:
    """Counts for the patient's data-quality dashboard. Real records of this user only; no health judgement."""
    from . import compatibility as C
    from . import readiness as R
    out: dict = {"service_version": SERVICE_VERSION, "model_version": M.MODEL_VERSION,
                 "unit_registry_version": U.get_registry().version, "readiness_version": R.READINESS_VERSION,
                 "notice": "Data quality describes how complete, consistent and confirmed your records are. It is "
                           "not a health score and says nothing about whether a result is good or bad.",
                 "vitals": _health_section(s, user_id)}
    if not lab_consented(s, user_id):
        out["laboratory"] = {"status": "not_authorized", "missing": M.MISSING_TEXT["not_authorized"]}
        return out
    views, hmacs = lab_views(s, user_id)
    confirmed = [v for v in views if v["confirmation"] == "confirmed"]
    groups, exclusions = groups_and_exclusions(s, user_id, confirmed, hmacs)
    incompatible_tests = []
    for tid in sorted({v["identity"]["test_id"] for v in confirmed if v["identity"]["test_id"]}):
        ser = C.series([v for v in confirmed if v["identity"]["test_id"] == tid], exclusions=exclusions)
        reasons = _count(p["excluded_reason"] for p in ser["points"]
                         if p["excluded_reason"] in ("unit_conversion_not_verified", "unit_not_comparable",
                                                     "unit_unknown"))
        if reasons:
            incompatible_tests.append({"test_id": tid, "plot_unit": ser["plot_unit"], "excluded": reasons,
                                       "plotted": ser["plotted_count"]})
    rows = labs.confirmed_history(s, user_id)
    readiness = {}
    for op in ("vital_score", "health_risk", "preventive_programs", "trend_chart", "patient_analytics"):
        kept, rep = R.filter_rows(s, user_id, rows, op)
        readiness[op] = {"considered": rep["considered"], "eligible": rep["eligible"],
                         "excluded_by_reason": _count(r for e in rep["excluded"] for r in e["reasons"])}
    corrected = sum(1 for v in views if M.PATIENT_CORRECTED in v["provenance"]["sources"])
    out["laboratory"] = {
        "status": "ok",
        "total_observations": len(views),
        "reports": len({v["report_id"] for v in views}),
        "confirmed": len(confirmed),
        "unconfirmed": sum(v["confirmation"] == "unconfirmed" for v in views),
        "excluded_at_review": sum(v["confirmation"] == "excluded" for v in views),
        "needing_correction": sum(v["confirmation"] == "confirmed" and v["validation"]["status"] != M.VALID
                                  for v in views),
        "validation": _count(v["validation"]["status"] for v in views),
        "validation_reasons": _count(r for v in views for r in v["validation"]["reasons"]),
        "by_provenance": _count(v["provenance"]["primary"] for v in views),
        "corrected_records": corrected,
        "amended_after_confirmation": sum(any(c["kind"] == "amendment" for c in v["correction_history"])
                                          for v in views),
        "duplicate_groups": sum(g["kind"] != "conflict" for g in groups),
        "duplicate_groups_needing_review": sum(g["kind"] != "conflict" and not g["decision"] for g in groups),
        "conflict_groups": sum(g["kind"] == "conflict" for g in groups),
        "conflict_groups_needing_review": sum(g["kind"] == "conflict" and not g["decision"] for g in groups),
        "incompatible_histories": incompatible_tests,
        "readiness": readiness,
        "categories": _count((v["identity"]["test_id"] or "unmapped") for v in confirmed),
    }
    return out


def review_groups(s: Session, user_id: str) -> list[dict]:
    if not lab_consented(s, user_id):
        raise ApiError(403, "consent_required", "Consent is required.", missing_consents=list(LAB_CONSENTS))
    views, hmacs = lab_views(s, user_id, confirmed_only=True)
    by_id = {v["observation_id"]: v for v in views}
    groups, exclusions = groups_and_exclusions(s, user_id, views, hmacs)
    out = []
    for g in groups:
        out.append({"group_id": g["group_id"], "kind": g["kind"], "test_id": g["test_id"],
                    "sample_date": g["sample_date"], "reasons": g["reasons"], "review_status": g["review_status"],
                    "decision": g["decision"], "allowed_decisions": list(DECISION_KINDS[g["kind"]]),
                    "observations": [{"observation_id": i, "report_id": by_id[i]["report_id"],
                                      "value": by_id[i]["current"]["value"],
                                      "comparator": by_id[i]["current"]["comparator"],
                                      "unit": by_id[i]["current"]["unit"],
                                      "confirmed_at": by_id[i]["dates"]["confirmation"],
                                      "used_in_calculations": i not in exclusions,
                                      "exclusion_reason": exclusions.get(i)} for i in g["observation_ids"]]})
    return out


def observations(s: Session, user_id: str, *, status: str | None = None, limit: int = 200) -> list[dict]:
    if not lab_consented(s, user_id):
        raise ApiError(403, "consent_required", "Consent is required.", missing_consents=list(LAB_CONSENTS))
    views, _ = lab_views(s, user_id)
    if status:
        if status not in M.VALIDATION_STATUSES:
            raise ApiError(400, "invalid_field", "Unknown status.", fields=["status"])
        views = [v for v in views if v["validation"]["status"] == status]
    views.sort(key=lambda v: (v["dates"]["sample"] or "", v["observation_id"]), reverse=True)
    return [{"observation_id": v["observation_id"], "report_id": v["report_id"], "test_id": v["identity"]["test_id"],
             "test_name": v["current"].get("test_name") or v["original"]["name"], "value": v["current"]["value"],
             "comparator": v["current"]["comparator"], "unit": v["current"]["unit"],
             "sample_date": v["dates"]["sample"], "confirmation": v["confirmation"],
             "validation": v["validation"], "provenance": v["provenance"],
             "loinc_mapping_category": v["identity"]["loinc_mapping_category"],
             "version": sum(c["kind"] == "amendment" for c in v["correction_history"])} for v in views[:limit]]
