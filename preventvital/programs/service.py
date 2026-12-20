"""
Preventive program service (PR 7): governance (shared clinical/governance.Registry), catalogue, eligibility runs,
prioritization, user-controlled enrollment, activities, progress and data lifecycle.

Selection of configurations
  * Approved programs run only if usable (Registry.approved_problem). If none is usable, synthetic programs that
    an operator marked `demo_active` run outside production, labelled as a demonstration. Production refuses them.
  * The prioritization policy must be in the same mode as the programs (approved with approved, demonstration with
    demonstration). Without one, eligible programs are listed unranked and nothing is primary.

Eligibility inputs (recorded, encrypted, in the run): confirmed observations with their PR 4 interpretation, the
current PR 6 risk evaluation (only if a program reads risk rules), the current Vital Score (only if a program reads
it), profile facts (only if a program's population needs them), program and policy snapshots, evaluation date.
Stated interests are taken from the request, used only for the interest match and never stored.

Enrollment is always the user's own action and never follows automatically from a flag.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import date, timedelta

from flask import current_app
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from ..clinical.governance import Registry
from ..clinical.service import ClinicalConfigError, checksum, is_production
from ..consent import service as consent
from ..core.db import utcnow
from ..core.errors import ApiError
from ..interpretation.service import population as profile_population
from ..labs import service as labs
from ..privacy.erasure import on_account_erasure
from ..risk import service as risk_service
from ..risk.models import RiskEvaluationInput
from ..score import service as score_service
from ..score.models import VitalScoreInput
from . import engine
from .config import (ACTIVITY_KINDS, PROGRAM_CATEGORIES, PrioritizationPolicy, ProgramConfig, parse_policy,
                     parse_program)
from .models import (PrioritizationPolicyRecord, ProgramActivityRecord, ProgramConfigRecord, ProgramEnrollment,
                     ProgramEvaluation, ProgramEvaluationInput)
from .schemas import (CRITICAL_FIRST_NOTE, DEMO_LABEL, EVIDENCE_INVALIDATED_NOTE, GENERAL_NOTE, LAB_HISTORY_NOTE,
                      PRODUCTION_NOTE, PROGRESS_NOTE, UNAVAILABLE_MESSAGE)


class ProgramConfigError(ClinicalConfigError):
    pass


PROGRAMS = Registry(model=ProgramConfigRecord, key="program_id", error=ProgramConfigError, noun="program",
                    parse=parse_program, validate=ProgramConfig.model_validate, single_active=False,
                    extra_columns=lambda conf: {"category": conf.category})
POLICIES = Registry(model=PrioritizationPolicyRecord, key="policy_id", error=ProgramConfigError,
                    noun="prioritization policy", parse=parse_policy, validate=PrioritizationPolicy.model_validate,
                    single_active=True)
REGISTRIES = {"program": PROGRAMS, "policy": POLICIES}


def _invalidate_current(s: Session) -> None:
    """A change to the active programs or policy makes every current eligibility run stale."""
    s.execute(update(ProgramEvaluation).where(ProgramEvaluation.status == "current").values(status="superseded"))


def create_draft(s, cfg, kind, data, *, actor_user_id):
    return REGISTRIES[kind].create_draft(s, cfg, data, actor_user_id=actor_user_id)


def review(s, cfg, kind, key, version, decision, *, approver_user_id, approver_name, note=None):
    rec = REGISTRIES[kind].review(s, cfg, key, version, decision, approver_user_id=approver_user_id,
                                  approver_name=approver_name, note=note)
    if rec.status == "approved":
        _invalidate_current(s)
    return rec


def retire(s, kind, key, version, *, actor_user_id):
    rec = REGISTRIES[kind].retire(s, key, version, actor_user_id=actor_user_id)
    _invalidate_current(s)
    return rec


def demo_activate(s, cfg, kind, key, version):
    rec = REGISTRIES[kind].demo_activate(s, cfg, key, version)
    _invalidate_current(s)
    return rec


# ------------------------------------------------------------------ selection
@dataclass(frozen=True)
class Active:
    record_id: str
    key: str
    version: int
    checksum: str
    mode: str
    approver_name: str | None
    approval_date: str | None
    config: dict

    def snapshot(self, key_name: str) -> dict:
        return {"record_id": self.record_id, key_name: self.key, "version": self.version, "checksum": self.checksum,
                "mode": self.mode, "approver_name": self.approver_name, "approval_date": self.approval_date,
                "config": self.config}


def _active(rec, key: str, mode: str) -> Active:
    approved = mode == "approved"
    return Active(rec.id, getattr(rec, key), rec.version, rec.checksum, mode,
                  rec.approver_name if approved else None,
                  rec.approval_date.isoformat() if approved and rec.approval_date else None, rec.config)


def _category_problem(rec: ProgramConfigRecord) -> str | None:
    return None if rec.config.get("category") == rec.category else "metadata_mismatch"


def active_programs(s: Session, cfg: dict, *, on: date | None = None) -> tuple[list[Active], str | None, list[str]]:
    from ..assurance.gates import release_problem  # Phase 9B: clinical release gates (production only)

    gate = release_problem(s, cfg, "preventive_program_matching")
    rows, mode, refused = PROGRAMS.active_rows(s, cfg, on or utcnow().date(),
                                               lambda rec: gate or _category_problem(rec))
    return sorted((_active(r, "program_id", mode) for r in rows), key=lambda a: (a.key, a.version)), mode, refused


def active_policy(s: Session, cfg: dict, programs_mode: str | None, *, on: date | None = None):
    """The single usable policy in the same mode as the programs, else None. Returns (policy, refused codes)."""
    from ..assurance.gates import release_problem

    gate = release_problem(s, cfg, "preventive_program_matching")
    rows, mode, refused = POLICIES.active_rows(s, cfg, on or utcnow().date(), lambda rec: gate)
    if not rows:
        return None, refused
    if len(rows) > 1:
        return None, sorted(set(refused + ["multiple_active_policies"]))
    if mode != programs_mode:
        return None, sorted(set(refused + ["policy_mode_mismatch"]))
    return _active(rows[0], "policy_id", mode), refused


# ------------------------------------------------------------------ catalogue (no personal data)
def _program_json(snap: dict) -> dict:
    conf = snap["config"]
    elig = conf.get("eligibility")
    demo = snap["mode"] == "demonstration"
    return {
        "program_id": snap["program_id"], "version": snap["version"], "category": conf["category"],
        "category_label": conf.get("category_label") or PROGRAM_CATEGORIES.get(conf["category"], conf["category"]),
        "name": conf["name"], "description": conf["description"], "educational_goals": conf["educational_goals"],
        "population": conf["population"]["description"], "interest_topics": conf.get("interest_topics", []),
        "activities": [{**a, "kind_label": ACTIVITY_KINDS[a["kind"]]} for a in conf["activities"]],
        "duration": conf.get("duration"), "clinical_references": conf["clinical_references"],
        "limitations": conf["limitations"], "has_eligibility_criteria": elig is not None,
        "required_evidence": required_evidence(conf),
        "review_status": {"status": "synthetic_demonstration" if demo else "clinician_approved",
                          "approved_by": snap.get("approver_name"), "approval_date": snap.get("approval_date")},
        "demonstration": demo, "demonstration_label": DEMO_LABEL if demo else None,
    }


def required_evidence(conf: dict) -> list[dict]:
    elig = conf.get("eligibility")
    if not elig:
        return []
    out = [{"kind": "lab_result", "test_id": o["test_id"], "unit": o["unit"], "required": o["required"],
            "max_age_days": o["max_age_days"]} for o in elig["observations"]]
    out += [{"kind": "risk_rule", "rule_id": r["rule_id"], "version": r.get("version"), "required": r["required"]}
            for r in elig["risk_rules"]]
    if elig.get("vital_score"):
        out.append({"kind": "vital_score", "required": elig["vital_score"]["required"]})
    return out


def catalogue(s: Session, cfg: dict) -> dict:
    programs, mode, refused = active_programs(s, cfg)
    if not programs:
        return {"status": engine.UNAVAILABLE, "message": UNAVAILABLE_MESSAGE, "note": PRODUCTION_NOTE,
                "programs": [], "mode": None, "demonstration": False, "demonstration_label": None,
                "refused_configuration_codes": refused, "categories": PROGRAM_CATEGORIES}
    demo = mode == "demonstration"
    return {"status": "available", "mode": mode, "demonstration": demo,
            "demonstration_label": DEMO_LABEL if demo else None, "note": GENERAL_NOTE,
            "programs": [_program_json(p.snapshot("program_id")) for p in programs],
            "refused_configuration_codes": refused, "categories": PROGRAM_CATEGORIES,
            "personalized": False}


# ------------------------------------------------------------------ eligibility runs
def _fingerprint(payload: dict) -> str:
    key = hashlib.sha256(b"preventvital-programs:" + str(current_app.secret_key).encode()).digest()
    return hmac.new(key, json.dumps(payload, sort_keys=True, default=str).encode(), hashlib.sha256).hexdigest()


def _risk_evidence(s: Session, cfg: dict, user_id: str) -> tuple[dict, list[tuple[str, str]]]:
    view = risk_service.evaluate(s, cfg, user_id)
    if view.get("status") != "evaluated":
        return {"mode": None, "evaluation_id": None, "results": {}}, []
    results = {r["rule_id"]: {"state": r["state"], "version": r["version"], "checksum": r["checksum"],
                              "supporting_observations": [o["observation_id"] for o in r["supporting_observations"]]}
               for c in view["categories"] for r in c["rules"]}
    links = s.execute(select(RiskEvaluationInput.observation_id, RiskEvaluationInput.report_id)
                      .where(RiskEvaluationInput.evaluation_id == view["evaluation_id"])).all()
    return {"mode": view["mode"], "evaluation_id": view["evaluation_id"], "results": results}, [tuple(x) for x in links]


def _score_evidence(s: Session, cfg: dict, user_id: str) -> tuple[dict | None, list[tuple[str, str]]]:
    view = score_service.current_score(s, cfg, user_id)
    if not view.get("snapshot_id"):
        return {"status": view.get("status"), "mode": None, "snapshot_id": None, "overall_score": None}, []
    links = s.execute(select(VitalScoreInput.observation_id, VitalScoreInput.report_id)
                      .where(VitalScoreInput.snapshot_id == view["snapshot_id"])).all()
    return ({"status": view["status"], "overall_score": view.get("overall_score"),
             "mode": "demonstration" if view.get("demonstration") else "approved",
             "snapshot_id": view["snapshot_id"]}, [tuple(x) for x in links])


def _needs_population(programs: list[Active]) -> bool:
    for p in programs:
        pop = p.config["population"]
        if (pop.get("sex", "any") != "any" or pop.get("age_min_years") is not None
                or pop.get("age_max_years") is not None or pop.get("pregnancy", "any") != "any"):
            return True
    return False


def unavailable(cfg: dict, refused: list[str], notices: list[dict]) -> dict:
    return {"status": engine.UNAVAILABLE, "message": UNAVAILABLE_MESSAGE, "note": PRODUCTION_NOTE,
            "refused_configuration_codes": refused, "environment": cfg["ENV_NAME"], "programs": [],
            "critical_notices": notices, "critical_notice_text": CRITICAL_FIRST_NOTE if notices else None,
            "priority": "critical_notices_first" if notices else "programs",
            "selection": None, "demonstration": False, "demonstration_label": None}


def evaluate(s: Session, cfg: dict, user_id: str) -> ProgramEvaluation | None:
    """Current eligibility run for the user (stored when anything changed). None when no program is usable."""
    programs, mode, refused = active_programs(s, cfg)
    if not programs:
        return None
    policy, policy_refused = active_policy(s, cfg, mode)
    needs_risk = any(p.config.get("eligibility") and p.config["eligibility"]["risk_rules"] for p in programs)
    needs_score = any(p.config.get("eligibility") and p.config["eligibility"].get("vital_score") for p in programs)
    wanted = {o["test_id"] for p in programs if p.config.get("eligibility")
              for o in p.config["eligibility"]["observations"]}
    profile = profile_population(s, user_id)
    inputs = risk_service.observation_inputs(s, cfg, user_id, wanted, profile) if wanted else []
    inputs, data_quality = risk_service.ready_inputs(s, user_id, inputs, "preventive_programs")
    risk, risk_links = _risk_evidence(s, cfg, user_id) if needs_risk else ({"mode": None, "results": {}}, [])
    score, score_links = _score_evidence(s, cfg, user_id) if needs_score else (None, [])
    pop = profile if _needs_population(programs) else {"age_years": None, "sex": None, "pregnancy": None}
    as_of = utcnow().date()
    tv = risk_service.terminology_verified()
    snaps = [p.snapshot("program_id") for p in programs]
    results = [engine.evaluate_program(p, inputs, risk, score, pop, as_of, tv) for p in snaps]
    pol_snap = policy.snapshot("policy_id") if policy else None
    selection = engine.prioritize(pol_snap, results)
    notices = risk_service.critical_notices(s, cfg, user_id)
    fp = _fingerprint({
        "engine": engine.ENGINE_VERSION, "mode": mode, "population": pop, "terminology_verified": tv,
        "programs": [(p["program_id"], p["version"], p["checksum"]) for p in snaps],
        "policy": (pol_snap["policy_id"], pol_snap["version"], pol_snap["checksum"]) if pol_snap else None,
        "inputs": inputs, "risk": risk, "score": score, "notices": notices,
        "results": [(r["program_id"], r["state"], r["state_reason"], [m["reason"] for m in r["missing_information"]])
                    for r in results],
    })
    current = s.scalars(select(ProgramEvaluation).where(ProgramEvaluation.user_id == user_id,
                                                        ProgramEvaluation.status == "current")).all()
    for row in current:
        if row.input_fingerprint == fp:
            return row
    for row in current:
        row.status = "superseded"
    row = ProgramEvaluation(
        user_id=user_id, status="current", synthetic=mode == "demonstration", engine_version=engine.ENGINE_VERSION,
        program_count=len(snaps), input_fingerprint=fp, evaluated_at=utcnow(),
        record={"as_of": as_of.isoformat(), "mode": mode, "inputs": inputs, "population_used": pop,
                "terminology_verified": tv, "risk": risk, "vital_score": score, "program_snapshots": snaps,
                "policy_snapshot": pol_snap, "results": results, "selection": selection,
                "critical_notices": notices, "refused_configuration_codes": sorted(set(refused + policy_refused)),
                "data_quality": data_quality},
    )
    s.add(row)
    s.flush()
    seen = set()
    for obs_id, rep_id in [(o["observation_id"], o["report_id"]) for o in inputs] + risk_links + score_links:
        if obs_id not in seen:
            seen.add(obs_id)
            s.add(ProgramEvaluationInput(user_id=user_id, evaluation_id=row.id, observation_id=obs_id,
                                         report_id=rep_id))
    s.flush()
    return row


def _open_enrollments(s: Session, user_id: str) -> dict[str, ProgramEnrollment]:
    rows = s.scalars(select(ProgramEnrollment).where(ProgramEnrollment.user_id == user_id,
                                                     ProgramEnrollment.open_slot == "open")).all()
    return {r.record["program"]["program_id"]: r for r in rows}


def _view(s: Session, row: ProgramEvaluation, interests: list[str]) -> dict:
    rec = row.record
    demo = rec["mode"] == "demonstration"
    snaps = {p["program_id"]: p for p in rec["program_snapshots"]}
    enrolled = _open_enrollments(s, row.user_id)
    programs = []
    for r in rec["results"]:
        snap = snaps[r["program_id"]]
        e = enrolled.get(r["program_id"])
        programs.append({**_program_json(snap), "eligibility": r,
                         "interest": engine.interest_match(snap["config"], interests),
                         "is_primary": bool(rec["selection"]["primary"]
                                            and rec["selection"]["primary"]["program_id"] == r["program_id"]),
                         "enrollment": {"id": e.id, "status": e.status} if e else None,
                         "why_shown": _why(r)})
    counts = {st: sum(r["state"] == st for r in rec["results"]) for st in engine.STATES}
    return {
        "status": "evaluated", "evaluation_id": row.id, "evaluation_status": row.status,
        "evaluated_at": row.evaluated_at.isoformat(), "as_of": rec["as_of"], "engine_version": row.engine_version,
        "mode": rec["mode"], "demonstration": demo, "demonstration_label": DEMO_LABEL if demo else None,
        "critical_notices": rec["critical_notices"],
        "critical_notice_text": CRITICAL_FIRST_NOTE if rec["critical_notices"] else None,
        # Clients must show critical notices before any program; a program suggestion never overrides them.
        "priority": "critical_notices_first" if rec["critical_notices"] else "programs",
        "programs": programs, "selection": rec["selection"], "counts": counts, "note": GENERAL_NOTE,
        "stated_interests": sorted(set(interests)),
        "refused_configuration_codes": rec.get("refused_configuration_codes", []),
        "data_quality": rec.get("data_quality"),
    }


def _why(r: dict) -> str:
    if r["state"] == engine.ELIGIBLE:
        return ("The program's approved eligibility criteria were met by your confirmed information: "
                + "; ".join(r["matched_conditions"]) + ".") if r["matched_conditions"] else \
            "The program's approved eligibility criteria were met by your confirmed information."
    if r["state"] == engine.UNAVAILABLE:
        return "Shown as a general educational program. It makes no claim about you."
    return r.get("note") or ""


def recommendations(s: Session, cfg: dict, user_id: str, interests: list[str]) -> dict:
    row = evaluate(s, cfg, user_id)
    if row is None:
        _, _, refused = active_programs(s, cfg)
        return unavailable(cfg, refused, risk_service.critical_notices(s, cfg, user_id))
    return _view(s, row, interests)


def _visible(cfg: dict, synthetic: bool) -> bool:
    return not (synthetic and is_production(cfg))


def reproduce(s: Session, cfg: dict, user_id: str, evaluation_id: str) -> dict:
    row = s.get(ProgramEvaluation, evaluation_id)
    if row is None or row.user_id != user_id or not _visible(cfg, row.synthetic):
        raise ApiError(404, "not_found", "Not found.")
    rec = row.record
    as_of = date.fromisoformat(rec["as_of"])
    checks = [checksum(p["config"]) == p["checksum"] for p in rec["program_snapshots"]]
    if rec["policy_snapshot"]:
        checks.append(checksum(rec["policy_snapshot"]["config"]) == rec["policy_snapshot"]["checksum"])
    again = [engine.evaluate_program(p, rec["inputs"], rec["risk"], rec["vital_score"], rec["population_used"], as_of,
                                     rec["terminology_verified"]) for p in rec["program_snapshots"]]
    sel = engine.prioritize(rec["policy_snapshot"], again)
    return {"evaluation_id": row.id, "engine_version_stored": row.engine_version,
            "engine_version_now": engine.ENGINE_VERSION, "checksums_verified": all(checks),
            "identical": all(checks) and again == rec["results"] and sel == rec["selection"]
            and row.engine_version == engine.ENGINE_VERSION}


def readiness(s: Session, cfg: dict) -> dict:
    programs, mode, refused = active_programs(s, cfg)
    policy, policy_refused = active_policy(s, cfg, mode)
    return {
        "environment": cfg["ENV_NAME"], "status": "available" if programs else engine.UNAVAILABLE, "mode": mode,
        "demonstration_label": DEMO_LABEL if mode == "demonstration" else None,
        "synthetic_configurations_allowed": not is_production(cfg),
        "programs": [{"program_id": p.key, "version": p.version, "category": p.config["category"],
                      "personalized_eligibility": p.config.get("eligibility") is not None,
                      "required_evidence": required_evidence(p.config)} for p in programs],
        "categories_without_programs": sorted(set(PROGRAM_CATEGORIES) - {p.config["category"] for p in programs}),
        "prioritization_policy": ({"status": "available", "policy_id": policy.key, "version": policy.version}
                                  if policy else {"status": "no_approved_policy",
                                                  "effect": "eligible programs are listed unranked, none primary"}),
        "refused_configuration_codes": sorted(set(refused + policy_refused)), "note": PRODUCTION_NOTE,
    }


def record_json(rec, kind: str) -> dict:
    key = "program_id" if kind == "program" else "policy_id"
    return {
        "id": rec.id, "kind": kind, key: getattr(rec, key), "version": rec.version,
        "category": getattr(rec, "category", None), "synthetic": rec.synthetic, "status": rec.status,
        "checksum": rec.checksum, "effective_date": rec.effective_date.isoformat(),
        "expiry_date": rec.expiry_date.isoformat() if rec.expiry_date else None, "created_by": rec.created_by,
        "created_at": rec.created_at.isoformat(), "approver_user_id": rec.approver_user_id,
        "approver_name": rec.approver_name,
        "approval_date": rec.approval_date.isoformat() if rec.approval_date else None,
        "review_note": rec.review_note, "retired_at": rec.retired_at.isoformat() if rec.retired_at else None,
        "config": rec.config,
    }


# ------------------------------------------------------------------ enrollment
TRANSITIONS = {  # action: (allowed from, to)
    "pause": ({"active"}, "paused"),
    "resume": ({"paused"}, "active"),
    "leave": ({"active", "paused"}, "left"),
}
GOAL_STATUSES = ("not_started", "in_progress", "achieved", "not_achieved")


def program_key(program_id: str) -> str:
    key = hashlib.sha256(b"preventvital-program-key:" + str(current_app.secret_key).encode()).digest()
    return hmac.new(key, program_id.encode(), hashlib.sha256).hexdigest()


def _clean_goals(goals) -> list[str]:
    if goals is None:
        return []
    if not isinstance(goals, list) or len(goals) > 5 or not all(isinstance(g, str) and 1 <= len(g.strip()) <= 200
                                                                 for g in goals):
        raise ApiError(400, "invalid_field", "Goals are up to 5 short texts (200 characters each).", fields=["goals"])
    return [g.strip() for g in goals]


def _owned_enrollment(s: Session, cfg: dict, user_id: str, enrollment_id: str) -> ProgramEnrollment:
    row = s.get(ProgramEnrollment, enrollment_id)
    if row is None or row.user_id != user_id or not _visible(cfg, row.synthetic):
        raise ApiError(404, "not_found", "Not found.")
    return row


def enrollment_json(cfg: dict, row: ProgramEnrollment, *, active_ids: set[str] | None = None) -> dict:
    rec = row.record
    prog = rec["program"]
    elig = rec.get("eligibility")
    return {
        "id": row.id, "status": row.status, "basis": row.basis, "evidence_status": row.evidence_status,
        "program": {k: prog[k] for k in ("program_id", "version", "name", "category", "category_label")},
        "program_active": None if active_ids is None else prog["program_id"] in active_ids,
        "goals": rec.get("goals", []), "eligibility": elig,
        "evidence_note": EVIDENCE_INVALIDATED_NOTE if row.evidence_status == "invalidated" else None,
        "enrolled_at": row.enrolled_at.isoformat(), "updated_at": row.updated_at.isoformat(),
        "left_at": row.left_at.isoformat() if row.left_at else None, "transitions": rec.get("transitions", []),
        "demonstration": row.synthetic, "demonstration_label": DEMO_LABEL if row.synthetic else None,
    }


def list_enrollments(s: Session, cfg: dict, user_id: str) -> dict:
    rows = s.scalars(select(ProgramEnrollment).where(ProgramEnrollment.user_id == user_id)
                     .order_by(ProgramEnrollment.enrolled_at, ProgramEnrollment.id)).all()
    programs, _, _ = active_programs(s, cfg)
    ids = {p.key for p in programs}
    return {"enrollments": [enrollment_json(cfg, r, active_ids=ids) for r in rows if _visible(cfg, r.synthetic)],
            "note": "You are never enrolled automatically. You can pause, resume, leave or delete at any time."}


def _eligibility_snapshot(row: ProgramEvaluation, result: dict) -> dict:
    return {"evaluation_id": row.id, "as_of": row.record["as_of"], "state": result["state"],
            "state_reason": result["state_reason"], "matched_conditions": result["matched_conditions"],
            "supporting_observations": [{k: o.get(k) for k in ("label", "value_as_reported", "unit_as_reported",
                                                               "sample_date", "observation_id")}
                                        for o in result["supporting_observations"]],
            "risk_evidence": [{k: r[k] for k in ("rule_id", "rule_version", "risk_state")}
                              for r in result["risk_evidence"]],
            "program_version": result["version"], "mode": result["mode"]}


def enroll(s: Session, cfg: dict, user_id: str, program_id, goals, confirm) -> ProgramEnrollment:
    if confirm is not True:
        raise ApiError(400, "confirmation_required",
                       "Confirm that you want to join this educational program. You are never enrolled automatically.")
    if not isinstance(program_id, str):
        raise ApiError(400, "invalid_field", "program_id is required.", fields=["program_id"])
    goals = _clean_goals(goals)
    programs, mode, _ = active_programs(s, cfg)
    prog = next((p for p in programs if p.key == program_id), None)
    if prog is None:
        raise ApiError(404, "program_unavailable", "This program is not available.")
    pkey = program_key(program_id)
    if s.scalar(select(ProgramEnrollment.id).where(ProgramEnrollment.user_id == user_id,
                                                   ProgramEnrollment.program_key == pkey,
                                                   ProgramEnrollment.open_slot == "open")) is not None:
        raise ApiError(409, "already_enrolled", "You are already taking part in this program.")
    eligibility, basis, evidence = None, "self_selected", "none"
    if not labs.missing_consents(s, user_id):
        row = evaluate(s, cfg, user_id)
        result = next((r for r in row.record["results"] if r["program_id"] == program_id), None) if row else None
        if result is not None and result["state"] != engine.UNAVAILABLE:
            if result["state"] == engine.NOT_ELIGIBLE and result["state_reason"] == "exclusion_applies":
                raise ApiError(409, "excluded_by_program_criteria",
                               "An exclusion in this program's approved criteria applies to you. Talk to your doctor "
                               "about which programs suit you.")
            eligibility, evidence = _eligibility_snapshot(row, result), "recorded"
            basis = "eligible" if result["state"] == engine.ELIGIBLE else "self_selected"
    snap = prog.snapshot("program_id")
    conf = snap["config"]
    now = utcnow()
    enrollment = ProgramEnrollment(
        user_id=user_id, program_key=pkey, open_slot="open", status="active", synthetic=mode == "demonstration",
        basis=basis, evidence_status=evidence, enrolled_at=now, updated_at=now,
        record={"program": {"program_id": snap["program_id"], "version": snap["version"],
                            "checksum": snap["checksum"], "mode": snap["mode"], "name": conf["name"],
                            "category": conf["category"],
                            "category_label": conf.get("category_label") or PROGRAM_CATEGORIES.get(conf["category"],
                                                                                                    conf["category"]),
                            "activities": conf["activities"], "duration": conf.get("duration"),
                            "lab_tests": sorted({o["test_id"] for o in (conf.get("eligibility") or {})
                                                 .get("observations", [])})},
                "goals": goals, "eligibility": eligibility,
                "transitions": [{"to": "active", "action": "enroll", "at": now.isoformat()}]},
    )
    s.add(enrollment)
    s.flush()
    return enrollment


def update_enrollment(s: Session, cfg: dict, user_id: str, enrollment_id: str, action, goals) -> ProgramEnrollment:
    row = _owned_enrollment(s, cfg, user_id, enrollment_id)
    if action is None and goals is None:
        raise ApiError(400, "invalid_request", "Send an action (pause, resume, leave) or goals.")
    rec = dict(row.record)
    now = utcnow()
    if goals is not None:
        if row.status == "left":
            raise ApiError(409, "invalid_transition", "You have left this program.")
        rec["goals"] = _clean_goals(goals)
    if action is not None:
        if action not in TRANSITIONS:
            raise ApiError(400, "invalid_field", "Action must be pause, resume or leave.", fields=["action"])
        allowed, to = TRANSITIONS[action]
        if row.status not in allowed:
            raise ApiError(409, "invalid_transition", f"Cannot {action} a program that is {row.status}.",
                           enrollment_status=row.status, action=action)
        if action == "resume":
            programs, _, _ = active_programs(s, cfg)
            if rec["program"]["program_id"] not in {p.key for p in programs}:
                raise ApiError(409, "program_unavailable", "This program is no longer available to resume.")
        rec["transitions"] = list(rec.get("transitions", [])) + [{"to": to, "action": action, "at": now.isoformat()}]
        row.status = to
        if to == "left":
            row.open_slot, row.left_at = None, now
    row.record = rec
    row.updated_at = now
    s.flush()
    return row


def delete_enrollment(s: Session, cfg: dict, user_id: str, enrollment_id: str) -> int:
    row = _owned_enrollment(s, cfg, user_id, enrollment_id)
    n = s.execute(delete(ProgramActivityRecord).where(ProgramActivityRecord.enrollment_id == row.id)).rowcount
    s.delete(row)
    s.flush()
    return n


def log_activity(s: Session, cfg: dict, user_id: str, enrollment_id: str, activity_id, note,
                 goal_status) -> ProgramActivityRecord:
    row = _owned_enrollment(s, cfg, user_id, enrollment_id)
    if row.status != "active":
        raise ApiError(409, "enrollment_not_active", f"This program is {row.status}; resume it to record activities.")
    acts = {a["activity_id"]: a for a in row.record["program"]["activities"]}
    if activity_id not in acts:
        raise ApiError(400, "invalid_field", "Unknown activity for this program.", fields=["activity_id"])
    if note is not None and (not isinstance(note, str) or len(note) > 500):
        raise ApiError(400, "invalid_field", "Note must be text under 500 characters.", fields=["note"])
    kind = acts[activity_id]["kind"]
    if goal_status is not None and (kind != "goal_check_in" or goal_status not in GOAL_STATUSES):
        raise ApiError(400, "invalid_field", "goal_status is only for goal check-ins: " + ", ".join(GOAL_STATUSES),
                       fields=["goal_status"])
    rec = ProgramActivityRecord(user_id=user_id, enrollment_id=row.id, completed_at=utcnow(),
                                record={"activity_id": activity_id, "kind": kind, "note": note,
                                        "goal_status": goal_status, "reported_by": "user"})
    s.add(rec)
    row.updated_at = utcnow()
    s.flush()
    return rec


def progress(s: Session, cfg: dict, user_id: str, enrollment_id: str) -> dict:
    """Completed activities and self-reported goal check-ins. Never a health outcome."""
    row = _owned_enrollment(s, cfg, user_id, enrollment_id)
    logs = s.scalars(select(ProgramActivityRecord).where(ProgramActivityRecord.enrollment_id == row.id)
                     .order_by(ProgramActivityRecord.completed_at, ProgramActivityRecord.id)).all()
    by_act: dict[str, list[ProgramActivityRecord]] = {}
    for log in logs:
        by_act.setdefault(log.record["activity_id"], []).append(log)
    activities = []
    for a in row.record["program"]["activities"]:
        done = by_act.get(a["activity_id"], [])
        last = done[-1].completed_at if done else None
        next_reminder = None
        if a.get("repeat_interval_days"):
            start = (last or row.enrolled_at).date()
            next_reminder = (start + timedelta(days=a["repeat_interval_days"])).isoformat()
        activities.append({"activity_id": a["activity_id"], "kind": a["kind"], "kind_label": ACTIVITY_KINDS[a["kind"]],
                           "title": a["title"], "completions": len(done),
                           "last_completed_at": last.isoformat() if last else None,
                           "repeat_interval_days": a.get("repeat_interval_days"),
                           "next_reminder_date": next_reminder,
                           "interval_source": a.get("interval_source")})
    total = len(activities)
    completed = sum(1 for a in activities if a["completions"])
    check_ins = [{"at": log.completed_at.isoformat(), "goal_status": log.record.get("goal_status"),
                  "note": log.record.get("note")} for log in logs if log.record["kind"] == "goal_check_in"]
    lab_history = None
    tests = row.record["program"].get("lab_tests") or []
    if tests and not labs.missing_consents(s, user_id):
        rows = [o for o in labs.confirmed_history(s, user_id) if o.get("test_id") in tests]
        # Phase 20B (DQ-13): display-only consumer, so annotate like VITA; never hide or recount.
        from ..dataquality import readiness
        notes = readiness.annotate(s, user_id, rows)
        lab_history = [{**{k: o.get(k) for k in ("test_id", "test_name", "value", "unit", "comparator",
                                                  "sample_date")},
                        "data_quality_status": (notes.get(o.get("observation_id")) or {}).get(
                            "status", "no_issue_detected")} for o in rows]
        lab_history.sort(key=lambda o: (o["test_id"], o.get("sample_date") or ""))
    return {
        "enrollment": enrollment_json(cfg, row),
        "summary": {"activities_total": total, "activities_completed": completed,
                    "activity_completion_percent": round(100 * completed / total) if total else 0,
                    "total_completions": len(logs), "measures": "completed activities only"},
        "activities": activities, "goals": row.record.get("goals", []), "goal_check_ins": check_ins,
        "log": [{"id": log.id, "activity_id": log.record["activity_id"], "at": log.completed_at.isoformat(),
                 "note": log.record.get("note"), "goal_status": log.record.get("goal_status")} for log in logs],
        "lab_history": lab_history, "lab_history_note": LAB_HISTORY_NOTE if lab_history is not None else None,
        "note": PROGRESS_NOTE,
    }


# ------------------------------------------------------------------ deletion, withdrawal, erasure
def _invalidate_evidence(s: Session, user_id: str, evaluation_ids: set[str] | None) -> int:
    """Strip lab-derived eligibility details from enrollments that relied on deleted evidence; keep participation."""
    n = 0
    for row in s.scalars(select(ProgramEnrollment).where(ProgramEnrollment.user_id == user_id,
                                                         ProgramEnrollment.evidence_status == "recorded")).all():
        elig = row.record.get("eligibility") or {}
        if evaluation_ids is None or elig.get("evaluation_id") in evaluation_ids:
            rec = dict(row.record)
            rec["eligibility"] = None
            row.record = rec
            row.evidence_status = "invalidated"
            n += 1
    return n


@labs.on_report_deletion
def on_report_deleted(s: Session, report) -> None:
    """Deleting a lab report deletes every eligibility run that read it (directly or through the risk evaluation or
    Vital Score it used) and invalidates enrollment evidence from those runs. Progress is kept."""
    ids = set(s.scalars(select(ProgramEvaluationInput.evaluation_id)
                        .where(ProgramEvaluationInput.report_id == report.id).distinct()))
    if ids:
        s.execute(delete(ProgramEvaluationInput).where(ProgramEvaluationInput.evaluation_id.in_(ids)))
        s.execute(delete(ProgramEvaluation).where(ProgramEvaluation.id.in_(ids),
                                                  ProgramEvaluation.user_id == report.user_id))
        _invalidate_evidence(s, report.user_id, ids)


def _nonzero(counts: dict) -> dict:
    """Report only what was actually erased (other modules' summaries follow the same shape)."""
    return {k: v for k, v in counts.items() if v}


def _erase_evaluations(s: Session, user_id: str) -> dict:
    s.execute(delete(ProgramEvaluationInput).where(ProgramEvaluationInput.user_id == user_id))
    n = s.execute(delete(ProgramEvaluation).where(ProgramEvaluation.user_id == user_id)).rowcount
    return _nonzero({"program_evaluations": n,
                     "program_enrollment_evidence_invalidated": _invalidate_evidence(s, user_id, None)})


def _erase_all(s: Session, user_id: str) -> dict:
    out = _erase_evaluations(s, user_id)
    out["program_activity_records"] = s.execute(delete(ProgramActivityRecord)
                                                .where(ProgramActivityRecord.user_id == user_id)).rowcount
    out["program_enrollments"] = s.execute(delete(ProgramEnrollment)
                                           .where(ProgramEnrollment.user_id == user_id)).rowcount
    return _nonzero(out)


consent.on_withdraw("lab_report_processing")(_erase_evaluations)
consent.on_withdraw("health_data_storage")(_erase_all)
on_account_erasure(_erase_all)

