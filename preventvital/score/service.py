"""
Vital Score service (PR 5): configuration governance, active-configuration selection,
snapshots, history and reproducibility.

Governance (same principles as PR 4 clinical rules)
  create_draft   admin (API) or operator (CLI): a validated configuration -> draft. Never approved on import.
  review         clinician only, never the submitter: approved | rejected, recorded with the clinician's
                 account, the name and qualification they enter, and a timestamp. Approving retires any
                 previously approved scoring configuration, so at most one formula is active.
  retire         clinician or admin.
  demo_activate  NON-PRODUCTION ONLY, synthetic configurations only, CLI only: makes a synthetic formula
                 available for demonstrations. It records no approver because nothing was approved.

Synthetic configurations can never be approved and never produce a score in production.
Without a usable configuration the API answers `scoring_configuration_unavailable` and shows no number.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from flask import current_app
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..clinical.service import ClinicalConfigError, _first_error, checksum, is_production
from ..consent import service as consent
from ..core.db import utcnow
from ..core.errors import ApiError
from ..interpretation.service import population as profile_population
from ..labs import service as labs
from ..privacy.erasure import on_account_erasure
from . import engine
from .config import ScoringConfig, parse_config
from .models import ScoringConfigRecord, VitalScoreInput, VitalScoreSnapshot
from .schemas import DEMO_LABEL, PRODUCTION_UNAVAILABLE_NOTE, UNAVAILABLE_MESSAGE


class ScoreConfigError(ClinicalConfigError):
    pass


# ------------------------------------------------------------------ governance
def create_draft(s: Session, cfg: dict, data: dict, *, actor_user_id: str | None) -> ScoringConfigRecord:
    try:
        conf = parse_config(data)
    except ValueError as exc:
        raise ScoreConfigError("invalid_configuration", _first_error(exc)) from exc
    if conf.synthetic and is_production(cfg):
        raise ScoreConfigError("synthetic_rejected", "Synthetic scoring configurations are not accepted in production.")
    exists = s.scalar(select(ScoringConfigRecord).where(ScoringConfigRecord.formula_id == conf.formula_id,
                                                        ScoringConfigRecord.version == conf.version))
    if exists is not None:
        raise ScoreConfigError("version_exists", "This formula version already exists; use a new version number.", 409)
    stored = conf.model_dump(mode="json")
    rec = ScoringConfigRecord(
        formula_id=conf.formula_id, version=conf.version, synthetic=conf.synthetic, config=stored,
        checksum=checksum(stored), effective_date=conf.effective_date, expiry_date=conf.expiry_date,
        status="draft", created_by=actor_user_id,
    )
    s.add(rec)
    s.flush()
    return rec


def get_record(s: Session, formula_id: str, version: int) -> ScoringConfigRecord:
    rec = s.scalar(select(ScoringConfigRecord).where(ScoringConfigRecord.formula_id == formula_id,
                                                     ScoringConfigRecord.version == version))
    if rec is None:
        raise ScoreConfigError("not_found", "Not found.", 404)
    return rec


def _validated(rec: ScoringConfigRecord) -> ScoringConfig:
    if checksum(rec.config) != rec.checksum:
        raise ScoreConfigError("checksum_mismatch", "Stored configuration does not match its checksum.", 409)
    try:
        conf = ScoringConfig.model_validate(rec.config)
    except ValueError as exc:
        raise ScoreConfigError("invalid_configuration", _first_error(exc), 409) from exc
    if (conf.formula_id, conf.version, conf.synthetic) != (rec.formula_id, rec.version, rec.synthetic):
        raise ScoreConfigError("metadata_mismatch", "Stored columns do not match the stored configuration.", 409)
    return conf


def review(s: Session, cfg: dict, formula_id: str, version: int, decision: str, *, approver_user_id: str,
           approver_name: str, note: str | None = None) -> ScoringConfigRecord:
    if decision not in ("approved", "rejected"):
        raise ScoreConfigError("invalid_decision", "Decision must be approved or rejected.")
    rec = get_record(s, formula_id, version)
    if rec.status != "draft":
        raise ScoreConfigError("not_draft", f"Only draft configurations can be reviewed (this one is {rec.status}).",
                               409)
    if rec.created_by and rec.created_by == approver_user_id:
        raise ScoreConfigError("self_review_forbidden",
                               "A configuration must be reviewed by someone other than the person who submitted it.",
                               403)
    if not approver_name or not approver_name.strip():
        raise ScoreConfigError("approver_name_required", "Enter your name and qualification as the reviewer.")
    if decision == "approved":
        if rec.synthetic:
            raise ScoreConfigError("synthetic_cannot_be_approved",
                                   "Synthetic scoring configurations are for demonstrations and tests only and can "
                                   "never be clinically approved.")
        conf = _validated(rec)
        if conf.expiry_date is not None and conf.expiry_date <= utcnow().date():
            raise ScoreConfigError("configuration_expired", "This configuration has already expired.", 409)
        for prev in s.scalars(select(ScoringConfigRecord).where(ScoringConfigRecord.status == "approved")).all():
            prev.status, prev.retired_at, prev.retired_by = "retired", utcnow(), approver_user_id
    rec.status = decision
    rec.approver_user_id = approver_user_id
    rec.approver_name = approver_name.strip()
    rec.approval_date = utcnow()
    rec.review_note = note
    return rec


def retire(s: Session, formula_id: str, version: int, *, actor_user_id: str | None) -> ScoringConfigRecord:
    rec = get_record(s, formula_id, version)
    if rec.status not in ("approved", "demo_active"):
        raise ScoreConfigError("not_active", "Only approved or demonstration-active configurations can be retired.",
                               409)
    rec.status, rec.retired_at, rec.retired_by = "retired", utcnow(), actor_user_id
    return rec


def demo_activate(s: Session, cfg: dict, formula_id: str, version: int) -> ScoringConfigRecord:
    if is_production(cfg):
        raise ScoreConfigError("demo_forbidden_in_production",
                               "Demonstration scoring is never available in production.", 403)
    rec = get_record(s, formula_id, version)
    if not rec.synthetic:
        raise ScoreConfigError("not_synthetic", "Only synthetic configurations can be activated for demonstration; "
                                                "real configurations need clinician approval.", 409)
    if rec.status not in ("draft", "retired"):
        raise ScoreConfigError("invalid_status", f"Cannot activate a {rec.status} configuration for demonstration.",
                               409)
    _validated(rec)
    for prev in s.scalars(select(ScoringConfigRecord).where(ScoringConfigRecord.status == "demo_active")).all():
        prev.status, prev.retired_at = "retired", utcnow()
    rec.status = "demo_active"
    return rec


# ------------------------------------------------------------------ selection
@dataclass(frozen=True)
class ActiveConfig:
    record_id: str
    formula_id: str
    version: int
    checksum: str
    mode: str  # "approved" | "demonstration"
    approver_name: str | None
    approval_date: str | None
    config: dict  # validated JSON form

    @property
    def demonstration(self) -> bool:
        return self.mode == "demonstration"

    def snapshot(self) -> dict:
        return {"record_id": self.record_id, "formula_id": self.formula_id, "version": self.version,
                "checksum": self.checksum, "mode": self.mode, "approver_name": self.approver_name,
                "approval_date": self.approval_date, "config": self.config}


def active_config(s: Session, cfg: dict, *, on: date | None = None) -> tuple[ActiveConfig | None, list[str]]:
    """The single usable configuration (approved first; synthetic demonstration only outside production)
    plus codes for stored configurations that were refused."""
    on = on or utcnow().date()
    refused: list[str] = []
    usable: list[ActiveConfig] = []
    for rec in s.scalars(select(ScoringConfigRecord).where(ScoringConfigRecord.status == "approved")
                         .order_by(ScoringConfigRecord.formula_id, ScoringConfigRecord.version)).all():
        code = _approved_problem(rec, on)
        if code:
            refused.append(code)
            continue
        usable.append(ActiveConfig(rec.id, rec.formula_id, rec.version, rec.checksum, "approved", rec.approver_name,
                                   rec.approval_date.isoformat(), rec.config))
    if len(usable) > 1:
        return None, sorted(set(refused + ["multiple_approved_configurations"]))
    if usable:
        return usable[0], sorted(set(refused))
    demos = s.scalars(select(ScoringConfigRecord).where(ScoringConfigRecord.status == "demo_active")).all()
    for rec in demos:
        if is_production(cfg):
            refused.append("synthetic_configuration_refused_in_production")
            continue
        if not rec.synthetic:
            refused.append("demo_status_on_real_configuration")
            continue
        try:
            _validated(rec)
        except ScoreConfigError as exc:
            refused.append(exc.code)
            continue
        if len(demos) == 1:
            return ActiveConfig(rec.id, rec.formula_id, rec.version, rec.checksum, "demonstration", None, None,
                                rec.config), sorted(set(refused))
        refused.append("multiple_demonstration_configurations")
    return None, sorted(set(refused))


def _approved_problem(rec: ScoringConfigRecord, on: date) -> str | None:
    if rec.synthetic:
        return "synthetic_configuration_refused"  # synthetic can never be approved; a row saying so was altered
    if not rec.approver_user_id or not rec.approver_name or rec.approval_date is None:
        return "approval_record_incomplete"
    if rec.created_by and rec.created_by == rec.approver_user_id:
        return "self_approval_refused"
    if rec.effective_date > on:
        return "configuration_not_yet_effective"
    if rec.expiry_date is not None and rec.expiry_date <= on:
        return "configuration_expired"
    try:
        conf = _validated(rec)
    except ScoreConfigError as exc:
        return exc.code
    if conf.effective_date != rec.effective_date or conf.expiry_date != rec.expiry_date:
        return "metadata_mismatch"
    return None


# ------------------------------------------------------------------ scoring
def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


def _fingerprint(payload: dict) -> str:
    key = hashlib.sha256(b"preventvital-vital-score:" + str(current_app.secret_key).encode()).digest()
    return hmac.new(key, json.dumps(payload, sort_keys=True, default=str).encode(), hashlib.sha256).hexdigest()


INPUT_FIELDS = ("observation_id", "report_id", "test_id", "value", "comparator", "unit", "canonical_value",
                "canonical_unit", "sample_date", "confirmed_at")


def _inputs(s: Session, user_id: str, conf: dict) -> list[dict]:
    wanted = {p["test_id"] for p in conf["parameters"]}
    rows = labs.confirmed_history(s, user_id)
    return [{k: r.get(k) for k in INPUT_FIELDS} for r in rows if r.get("test_id") in wanted]


def unavailable(refused: list[str], cfg: dict) -> dict:
    return {
        "status": engine.STATUS_UNAVAILABLE,
        "overall_score": None,
        "domains": [],
        "message": UNAVAILABLE_MESSAGE,
        "note": PRODUCTION_UNAVAILABLE_NOTE,
        "refused_configuration_codes": refused,
        "clinical_validation": {"status": "no_approved_methodology", "demonstration": False},
        "environment": cfg["ENV_NAME"],
    }


def _validation(active: dict) -> dict:
    if active["mode"] == "demonstration":
        return {"status": "synthetic_demonstration", "demonstration": True, "label": DEMO_LABEL,
                "approved_by": None, "approval_date": None}
    return {"status": "clinician_approved_configuration", "demonstration": False, "label": None,
            "approved_by": active["approver_name"], "approval_date": active["approval_date"]}


def _snapshot_json(row: VitalScoreSnapshot, *, full: bool = True) -> dict:
    rec = row.record
    res, active = rec["result"], rec["configuration"]
    out = {
        "snapshot_id": row.id,
        "status": res["status"],
        "snapshot_status": row.status,
        "calculated_at": row.calculated_at.isoformat(),
        "as_of": res["as_of"],
        "overall_score": res["overall_score"],
        "scale": res["scale"],
        "coverage": res["coverage"],
        "confidence": res["confidence"],
        "domains": res["domains"],
        "formula": {"formula_id": row.formula_id, "version": row.formula_version, "checksum": row.config_checksum,
                    "title": active["config"]["title"], "engine_version": row.engine_version},
        "clinical_validation": _validation(active),
        "demonstration": active["mode"] == "demonstration",
        "demonstration_label": DEMO_LABEL if active["mode"] == "demonstration" else None,
    }
    if full:
        out.update(
            parameters=res["parameters"],
            missing_parameters=res["missing_parameters"],
            explanation=res["explanation"],
            missing_data_note=res["missing_data_note"],
            limitations=res["limitations"],
            status_reason=res.get("status_reason"),
            references=active["config"]["clinical_references"],
            population=active["config"]["population"]["description"],
        )
    return out


def current_score(s: Session, cfg: dict, user_id: str) -> dict:
    """Current score for the user, stored as a snapshot whenever the inputs or configuration changed."""
    active, refused = active_config(s, cfg)
    if active is None:
        return unavailable(refused, cfg)
    snap = active.snapshot()
    inputs = _inputs(s, user_id, active.config)
    pop = profile_population(s, user_id)
    result = engine.compute(active.config, inputs, pop, utcnow().date())
    fp = _fingerprint({
        "engine": engine.ENGINE_VERSION, "config": active.checksum, "mode": active.mode, "population": pop,
        "status": result["status"],
        "parameters": [(p["parameter_id"], p["used"], p["excluded_reason"], p["input"]) for p in result["parameters"]],
    })
    current = s.scalars(select(VitalScoreSnapshot).where(VitalScoreSnapshot.user_id == user_id,
                                                         VitalScoreSnapshot.status == "current")).all()
    for row in current:
        if row.input_fingerprint == fp:
            return _snapshot_json(row)
    for row in current:
        row.status = "superseded"
    used = [p["input"] for p in result["parameters"] if p["input"]]
    row = VitalScoreSnapshot(
        user_id=user_id, status="current", score_status=result["status"], formula_id=active.formula_id,
        formula_version=active.version, config_checksum=active.checksum, synthetic=active.demonstration,
        engine_version=engine.ENGINE_VERSION, input_fingerprint=fp, calculated_at=utcnow(),
        record={"inputs": inputs, "population_used": pop, "configuration": snap, "result": result},
    )
    s.add(row)
    s.flush()
    seen = set()
    for i in used:
        if i["observation_id"] in seen:
            continue
        seen.add(i["observation_id"])
        s.add(VitalScoreInput(user_id=user_id, snapshot_id=row.id, observation_id=i["observation_id"],
                              report_id=i["report_id"]))
    # Every candidate input, not only the one selected, links the snapshot to the reports it read.
    for i in inputs:
        if i["observation_id"] not in seen:
            seen.add(i["observation_id"])
            s.add(VitalScoreInput(user_id=user_id, snapshot_id=row.id, observation_id=i["observation_id"],
                                  report_id=i["report_id"]))
    s.flush()
    return _snapshot_json(row)


def _visible(cfg: dict, row: VitalScoreSnapshot) -> bool:
    """Demonstration snapshots are never shown in production (they cannot be created there either)."""
    return not (row.synthetic and is_production(cfg))


def _comparable(a: VitalScoreSnapshot, b: VitalScoreSnapshot) -> bool:
    return (a.formula_id, a.formula_version, a.config_checksum, a.synthetic) == (
        b.formula_id, b.formula_version, b.config_checksum, b.synthetic)


CHANGE_NOTE = ("The change is simple arithmetic between two scores calculated with the same formula version. "
               "It is not an assessment of whether your health improved or worsened.")


def history(s: Session, cfg: dict, user_id: str, *, limit: int = 50) -> dict:
    rows = [r for r in s.scalars(select(VitalScoreSnapshot).where(VitalScoreSnapshot.user_id == user_id)
                                 .order_by(VitalScoreSnapshot.calculated_at, VitalScoreSnapshot.id)).all()
            if _visible(cfg, r)]
    out, prev = [], None
    for r in rows:
        item = _snapshot_json(r, full=False)
        item["contributing_parameters"] = [
            {"parameter_id": p["parameter_id"], "label": p["label"], "domain": p["domain"],
             "contribution_to_overall": p["contribution_to_overall"]}
            for p in r.record["result"]["parameters"] if p["used"]]
        item["missing_parameters"] = [m["parameter_id"] for m in r.record["result"]["missing_parameters"]]
        item["change_from_previous"] = _change(prev, r) if prev is not None else None
        out.append(item)
        prev = r
    out = out[-limit:]
    return {"order": "oldest_first", "snapshots": out, "change_note": CHANGE_NOTE, "trend_assessment": None}


def _change(a: VitalScoreSnapshot, b: VitalScoreSnapshot) -> dict:
    ra, rb = a.record["result"], b.record["result"]
    if not _comparable(a, b):
        return {"comparable": False, "reason": "different_formula_version", "delta": None, "assessment": None}
    if ra["overall_score"] is None or rb["overall_score"] is None:
        return {"comparable": False, "reason": "score_not_available", "delta": None, "assessment": None}
    da = {d["domain_id"]: d["score"] for d in ra["domains"]}
    domain_deltas = {d["domain_id"]: (str(Decimal(d["score"]) - Decimal(da[d["domain_id"]]))
                                      if d["score"] is not None and da.get(d["domain_id"]) is not None else None)
                     for d in rb["domains"]}
    return {"comparable": True, "reason": None,
            "delta": str(Decimal(rb["overall_score"]) - Decimal(ra["overall_score"])),
            "domain_deltas": domain_deltas, "assessment": None}


def domains(s: Session, cfg: dict, user_id: str) -> dict:
    cur = current_score(s, cfg, user_id)
    if cur["status"] == engine.STATUS_UNAVAILABLE:
        return {**cur, "domain_history": {}}
    hist = history(s, cfg, user_id)["snapshots"]
    dh: dict[str, list] = {}
    for h in hist:
        if (h["formula"]["formula_id"], h["formula"]["version"]) != (cur["formula"]["formula_id"],
                                                                    cur["formula"]["version"]):
            continue  # other formula versions are not comparable
        for d in h["domains"]:
            dh.setdefault(d["domain_id"], []).append({"snapshot_id": h["snapshot_id"], "as_of": h["as_of"],
                                                       "score": d["score"], "coverage": d["coverage"]})
    params = {}
    for p in cur["parameters"]:
        params.setdefault(p["domain"], []).append(p)
    return {"status": cur["status"], "formula": cur["formula"], "clinical_validation": cur["clinical_validation"],
            "demonstration": cur["demonstration"], "demonstration_label": cur["demonstration_label"],
            "domains": [{**d, "parameters": params.get(d["domain_id"], [])} for d in cur["domains"]],
            "domain_history": dh, "change_note": CHANGE_NOTE}


def reproduce(s: Session, cfg: dict, user_id: str, snapshot_id: str) -> dict:
    row = s.get(VitalScoreSnapshot, snapshot_id)
    if row is None or row.user_id != user_id or not _visible(cfg, row):
        raise ApiError(404, "not_found", "Not found.")
    rec = row.record
    conf = rec["configuration"]
    stored_ok = checksum(conf["config"]) == row.config_checksum == conf["checksum"]
    again = engine.compute(conf["config"], rec["inputs"], rec["population_used"],
                           date.fromisoformat(rec["result"]["as_of"]))
    return {"snapshot_id": row.id, "engine_version_stored": row.engine_version,
            "engine_version_now": engine.ENGINE_VERSION, "configuration_checksum_verified": stored_ok,
            "identical": stored_ok and again == rec["result"] and row.engine_version == engine.ENGINE_VERSION}


def readiness(s: Session, cfg: dict) -> dict:
    active, refused = active_config(s, cfg)
    return {
        "environment": cfg["ENV_NAME"],
        "status": "available" if active else engine.STATUS_UNAVAILABLE,
        "mode": active.mode if active else None,
        "formula": {"formula_id": active.formula_id, "version": active.version, "checksum": active.checksum,
                    "approved_by": active.approver_name, "approval_date": active.approval_date} if active else None,
        "demonstration_label": DEMO_LABEL if active and active.demonstration else None,
        "synthetic_configurations_allowed": not is_production(cfg),
        "refused_configuration_codes": refused,
        "proposed_domains_note": "Domains, weights and formulas are proposals until a clinician approves a "
                                 "configuration. None are approved in this software.",
        "note": PRODUCTION_UNAVAILABLE_NOTE,
    }


def record_json(rec: ScoringConfigRecord, *, include_config: bool = True) -> dict:
    out = {
        "id": rec.id, "formula_id": rec.formula_id, "version": rec.version, "synthetic": rec.synthetic,
        "status": rec.status, "checksum": rec.checksum, "effective_date": rec.effective_date.isoformat(),
        "expiry_date": rec.expiry_date.isoformat() if rec.expiry_date else None, "created_by": rec.created_by,
        "created_at": rec.created_at.isoformat(), "approver_user_id": rec.approver_user_id,
        "approver_name": rec.approver_name,
        "approval_date": rec.approval_date.isoformat() if rec.approval_date else None,
        "review_note": rec.review_note, "retired_at": rec.retired_at.isoformat() if rec.retired_at else None,
        "title": rec.config.get("title"), "population": (rec.config.get("population") or {}).get("description"),
        "clinical_references": rec.config.get("clinical_references"), "limitations": rec.config.get("limitations"),
    }
    if include_config:
        out["config"] = rec.config
    return out


# ------------------------------------------------------------------ deletion and erasure
@labs.on_report_deletion
def on_report_deleted(s: Session, report) -> None:
    """Deleting a lab report deletes every score snapshot that read any of its results."""
    ids = list(s.scalars(select(VitalScoreInput.snapshot_id).where(VitalScoreInput.report_id == report.id)
                         .distinct()))
    if ids:
        s.execute(delete(VitalScoreInput).where(VitalScoreInput.snapshot_id.in_(ids)))
        s.execute(delete(VitalScoreSnapshot).where(VitalScoreSnapshot.id.in_(ids),
                                                   VitalScoreSnapshot.user_id == report.user_id))


def _erase_all(s: Session, user_id: str) -> dict:
    s.execute(delete(VitalScoreInput).where(VitalScoreInput.user_id == user_id))
    n = s.execute(delete(VitalScoreSnapshot).where(VitalScoreSnapshot.user_id == user_id)).rowcount
    return {"vital_score_snapshots": n}


consent.on_withdraw("lab_report_processing")(_erase_all)
on_account_erasure(_erase_all)
