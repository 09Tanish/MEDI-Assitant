"""
Health Risk Engine service (PR 6): rule governance (shared clinical/governance.Registry),
active-rule selection, evaluation runs, history, reproducibility and erasure.

Rule selection
  * Approved rules run only if usable (see Registry.approved_problem). Several categories and rules
    can be active at once; at most one approved version per rule_id.
  * Synthetic rules can never be approved. Outside production an operator may mark them
    `demo_active`; they then run ONLY when no approved rule exists, and every result carries the
    demonstration label. In production they are refused.
  * No usable rule: `clinical_configuration_unavailable`, nothing stored.

Evaluation inputs (all recorded in the encrypted run record):
  confirmed observations for the tests the rules read, each with its PR 4 deterministic interpretation
  (approved clinical rules only), the profile facts the rules' populations need, the rule snapshots,
  the catalogue terminology status and the evaluation date. No Vital Score dependency, no language model.

Approved critical-value outcomes (and critical flags printed by the laboratory) are returned as
`critical_notices`, ahead of every risk insight.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import date

from flask import current_app
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from ..clinical import service as clinical
from ..clinical.governance import Registry
from ..clinical.service import ClinicalConfigError, checksum, is_production
from ..consent import service as consent
from ..core.db import utcnow
from ..core.errors import ApiError
from ..interpretation import engine as interp_engine
from ..interpretation.service import INPUT_FIELDS as INTERP_INPUT_FIELDS
from ..interpretation.service import population as profile_population
from ..labs import service as labs
from ..labs.catalogue import get_catalogue
from ..privacy.erasure import on_account_erasure
from . import engine
from .config import CATEGORY_COVERAGE, RISK_CATEGORIES, RiskRuleConfig, parse_config
from .models import RiskEvaluation, RiskEvaluationInput, RiskRuleRecord
from .schemas import (CATEGORY_UNAVAILABLE, CRITICAL_FIRST_NOTE, DEMO_LABEL, GENERAL_NOTE, PRODUCTION_NOTE,
                      UNAVAILABLE_MESSAGE)


class RiskConfigError(ClinicalConfigError):
    pass


REGISTRY = Registry(model=RiskRuleRecord, key="rule_id", error=RiskConfigError, noun="risk rule",
                    parse=parse_config, validate=RiskRuleConfig.model_validate, single_active=False,
                    extra_columns=lambda conf: {"category": conf.category})


def _invalidate_current(s: Session) -> None:
    """A change to the active rule set makes every current evaluation stale."""
    s.execute(update(RiskEvaluation).where(RiskEvaluation.status == "current").values(status="superseded"))


def create_draft(s, cfg, data, *, actor_user_id):
    return REGISTRY.create_draft(s, cfg, data, actor_user_id=actor_user_id)


def review(s, cfg, rule_id, version, decision, *, approver_user_id, approver_name, note=None):
    rec = REGISTRY.review(s, cfg, rule_id, version, decision, approver_user_id=approver_user_id,
                          approver_name=approver_name, note=note)
    if rec.status == "approved":
        _invalidate_current(s)
    return rec


def retire(s, rule_id, version, *, actor_user_id):
    rec = REGISTRY.retire(s, rule_id, version, actor_user_id=actor_user_id)
    _invalidate_current(s)
    return rec


def demo_activate(s, cfg, rule_id, version):
    rec = REGISTRY.demo_activate(s, cfg, rule_id, version)
    _invalidate_current(s)
    return rec


# ------------------------------------------------------------------ selection
@dataclass(frozen=True)
class ActiveRule:
    record_id: str
    rule_id: str
    version: int
    checksum: str
    mode: str  # approved | demonstration
    approver_name: str | None
    approval_date: str | None
    config: dict

    def snapshot(self) -> dict:
        return {"record_id": self.record_id, "rule_id": self.rule_id, "version": self.version,
                "checksum": self.checksum, "mode": self.mode, "approver_name": self.approver_name,
                "approval_date": self.approval_date, "config": self.config}


def _category_problem(rec: RiskRuleRecord) -> str | None:
    return None if rec.config.get("category") == rec.category else "metadata_mismatch"


def active_rules(s: Session, cfg: dict, *, on: date | None = None) -> tuple[list[ActiveRule], list[str], str | None]:
    on = on or utcnow().date()
    from ..assurance.gates import release_problem  # Phase 9B: clinical release gates (production only)

    gate = release_problem(s, cfg, "health_risk_rules")
    refused: list[str] = []
    approved: dict[str, list[ActiveRule]] = {}
    for rec in REGISTRY.rows(s, "approved"):
        code = gate or REGISTRY.approved_problem(rec, on) or _category_problem(rec)
        if code:
            refused.append(code)
            continue
        approved.setdefault(rec.rule_id, []).append(
            ActiveRule(rec.id, rec.rule_id, rec.version, rec.checksum, "approved", rec.approver_name,
                       rec.approval_date.isoformat(), rec.config))
    usable = []
    for versions in approved.values():
        if len(versions) > 1:
            refused.append("multiple_approved_versions")  # only possible by editing the database
            continue
        usable.extend(versions)
    if usable:
        return usable, sorted(set(refused)), "approved"
    demos = []
    for rec in REGISTRY.rows(s, "demo_active"):
        code = REGISTRY.demo_problem(cfg, rec) or _category_problem(rec)
        if code:
            refused.append(code)
            continue
        demos.append(ActiveRule(rec.id, rec.rule_id, rec.version, rec.checksum, "demonstration", None, None,
                                rec.config))
    if demos:
        return demos, sorted(set(refused)), "demonstration"
    return [], sorted(set(refused)), None


def terminology_verified() -> bool:
    """True only when the lab catalogue's terminology mappings have been approved by a reviewer."""
    return (get_catalogue().review or {}).get("status") == "APPROVED"


# ------------------------------------------------------------------ inputs
def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


def _fingerprint(payload: dict) -> str:
    key = hashlib.sha256(b"preventvital-risk-engine:" + str(current_app.secret_key).encode()).digest()
    return hmac.new(key, json.dumps(payload, sort_keys=True, default=str).encode(), hashlib.sha256).hexdigest()


_OBS_FIELDS = tuple(dict.fromkeys(("observation_id", "report_id", "confirmed_at") + INTERP_INPUT_FIELDS))


def _inputs(s: Session, cfg: dict, user_id: str, rules: list[ActiveRule], pop: dict) -> list[dict]:
    return observation_inputs(s, cfg, user_id, {o["test_id"] for r in rules for o in r.config["observations"]}, pop)


def ready_inputs(s: Session, user_id: str, inputs: list[dict], operation: str) -> tuple[list[dict], dict]:
    """Phase 20 readiness filter applied AFTER critical notices were taken from the unfiltered inputs."""
    from ..dataquality import readiness
    return readiness.filter_rows(s, user_id, inputs, operation)


def observation_inputs(s: Session, cfg: dict, user_id: str, wanted: set[str] | None, pop: dict) -> list[dict]:
    """Confirmed observations (all tests when `wanted` is None), each with its PR 4 deterministic interpretation
    computed from approved clinical rules only. Shared with the program engine (PR 7)."""
    rows = [r for r in labs.confirmed_history(s, user_id) if wanted is None or r.get("test_id") in wanted]
    clinical_rules: dict[str, list[dict]] = {}
    out = []
    for r in rows:
        obs = {k: r.get(k) for k in _OBS_FIELDS}
        tid = obs["test_id"]
        if tid not in clinical_rules:
            active, _refused = clinical.active_rules(s, cfg, tid)
            clinical_rules[tid] = [a.snapshot() for a in active]
        interp_in = {k: obs.get(k) for k in INTERP_INPUT_FIELDS}
        res = interp_engine.interpret(interp_in, clinical_rules[tid], pop)
        obs["interpretation"] = {
            "engine_version": res["engine_version"], "result_state": res["result_state"], "basis": res["basis"],
            "critical_value": res["clinical_rules"]["critical_value"]["status"],
            "critical_message": res["clinical_rules"]["critical_value"]["message"],
            "printed_critical": res["lab_printed_flag"]["printed_critical"],
            "clinical_rule_versions": [(c["rule_id"], c["version"], c["checksum"]) for c in clinical_rules[tid]],
        }
        out.append(obs)
    return out


def _critical_notices(inputs: list[dict]) -> list[dict]:
    notices = []
    for o in sorted(inputs, key=lambda x: (x.get("sample_date") or "", x.get("test_id") or ""), reverse=True):
        it = o["interpretation"]
        source = ("approved_clinical_rule" if it["critical_value"] == "matched"
                  else "laboratory_printed_flag" if it["printed_critical"] else None)
        if source:
            notices.append({"observation_id": o["observation_id"], "test_id": o["test_id"],
                            "test_name": o.get("test_name"), "value": o.get("value"), "unit": o.get("unit"),
                            "sample_date": o.get("sample_date"), "source": source,
                            "message": it["critical_message"] if source == "approved_clinical_rule" else
                            "The laboratory marked this result as critical. Contact your doctor or the laboratory "
                            "promptly; if you feel unwell, call 112."})
    return notices


def critical_notices(s: Session, cfg: dict, user_id: str) -> list[dict]:
    """Critical notices over ALL confirmed results (approved critical-value rules or laboratory critical flags),
    independent of any risk rule. Used by features that must show them first (PR 7 programs)."""
    return _critical_notices(observation_inputs(s, cfg, user_id, None, profile_population(s, user_id)))


# ------------------------------------------------------------------ evaluation
def unavailable(cfg: dict, refused: list[str]) -> dict:
    return {"status": engine.UNAVAILABLE, "message": UNAVAILABLE_MESSAGE, "note": PRODUCTION_NOTE,
            "refused_configuration_codes": refused, "environment": cfg["ENV_NAME"], "critical_notices": [],
            "categories": [{"category": c, "label": label, "state": engine.UNAVAILABLE, "rules": [],
                            "message": CATEGORY_UNAVAILABLE} for c, label in RISK_CATEGORIES.items()],
            "demonstration": False, "demonstration_label": None,
            "review_status": {"status": "no_approved_rules"}}


def _category_state(rules: list[dict]) -> str:
    states = {r["state"] for r in rules}
    for s in (engine.MATCHED, engine.INSUFFICIENT, engine.NOT_MATCHED):
        if s in states:
            return s
    return engine.NOT_APPLICABLE


def _view(row: RiskEvaluation) -> dict:
    rec = row.record
    by_cat: dict[str, list] = {}
    for r in rec["results"]:
        by_cat.setdefault(r["category"], []).append(r)
    demo = rec["mode"] == "demonstration"
    cats = []
    for c, label in RISK_CATEGORIES.items():
        rules = sorted(by_cat.get(c, []), key=lambda r: (r["rule_id"], r["version"]))
        cats.append({"category": c, "label": label, "rules": rules,
                     "state": _category_state(rules) if rules else engine.UNAVAILABLE,
                     "message": None if rules else CATEGORY_UNAVAILABLE,
                     "catalogue_gaps": CATEGORY_COVERAGE[c]["not_in_catalogue"]})
    counts = {s: sum(r["state"] == s for r in rec["results"]) for s in engine.STATES if s != engine.UNAVAILABLE}
    return {
        "status": "evaluated", "evaluation_id": row.id, "evaluation_status": row.status,
        "evaluated_at": row.evaluated_at.isoformat(), "as_of": rec["as_of"], "engine_version": row.engine_version,
        "mode": rec["mode"], "demonstration": demo, "demonstration_label": DEMO_LABEL if demo else None,
        "critical_notices": rec["critical_notices"],
        "critical_notice_text": CRITICAL_FIRST_NOTE if rec["critical_notices"] else None,
        # Clients must show critical notices before any risk insight; a risk flag never overrides them.
        "priority": "critical_notices_first" if rec["critical_notices"] else "risk_insights",
        "categories": cats, "counts": counts, "note": GENERAL_NOTE, "data_quality": rec.get("data_quality"),
        "review_status": {"status": "synthetic_demonstration" if demo else "clinician_approved_rules",
                          "rules": [{"rule_id": r["rule_id"], "version": r["version"],
                                     "approved_by": r["approver_name"], "approval_date": r["approval_date"]}
                                    for r in rec["rule_snapshots"]]},
        "refused_configuration_codes": rec.get("refused_configuration_codes", []),
    }


def evaluate(s: Session, cfg: dict, user_id: str) -> dict:
    rules, refused, mode = active_rules(s, cfg)
    if not rules:
        return unavailable(cfg, refused)
    profile = profile_population(s, user_id)
    all_inputs = _inputs(s, cfg, user_id, rules, profile)  # PR 4 interpretation sees the profile only via its rules
    # Critical notices use EVERY confirmed input; data-quality readiness only narrows what the rules may rely on.
    inputs, data_quality = ready_inputs(s, user_id, all_inputs, "health_risk")
    # Profile facts are kept in the record (and used by the risk engine) only when a rule's population needs them.
    needs = any(r.config["population"].get("sex", "any") != "any" or r.config["population"].get("age_min_years")
                is not None or r.config["population"].get("age_max_years") is not None
                or r.config["population"].get("pregnancy", "any") != "any" for r in rules)
    pop = profile if needs else {"age_years": None, "sex": None, "pregnancy": None}
    as_of = utcnow().date()
    tv = terminology_verified()
    snaps = [r.snapshot() for r in sorted(rules, key=lambda r: (r.rule_id, r.version))]
    results = [engine.evaluate_rule(r, inputs, pop, as_of, tv) for r in snaps]
    fp = _fingerprint({
        "engine": engine.ENGINE_VERSION, "mode": mode, "population": pop, "terminology_verified": tv,
        "rules": [(r["rule_id"], r["version"], r["checksum"]) for r in snaps],
        "inputs": inputs,
        "critical_notice_inputs": sorted(n["observation_id"] for n in _critical_notices(all_inputs)),
        "results": [(r["rule_id"], r["state"], r["state_reason"], [m["reason"] for m in r["missing_information"]])
                    for r in results],
    })
    current = s.scalars(select(RiskEvaluation).where(RiskEvaluation.user_id == user_id,
                                                     RiskEvaluation.status == "current")).all()
    for row in current:
        if row.input_fingerprint == fp:
            return _view(row)
    for row in current:
        row.status = "superseded"
    row = RiskEvaluation(
        user_id=user_id, status="current", synthetic=mode == "demonstration", engine_version=engine.ENGINE_VERSION,
        rule_count=len(snaps), input_fingerprint=fp, evaluated_at=utcnow(),
        record={"as_of": as_of.isoformat(), "mode": mode, "inputs": inputs, "population_used": pop,
                "terminology_verified": tv, "rule_snapshots": snaps, "results": results,
                "critical_notices": _critical_notices(all_inputs), "refused_configuration_codes": refused,
                "data_quality": data_quality},
    )
    s.add(row)
    s.flush()
    seen = set()
    for o in inputs:
        if o["observation_id"] not in seen:
            seen.add(o["observation_id"])
            s.add(RiskEvaluationInput(user_id=user_id, evaluation_id=row.id, observation_id=o["observation_id"],
                                      report_id=o["report_id"]))
    s.flush()
    return _view(row)


def _visible(cfg: dict, row: RiskEvaluation) -> bool:
    return not (row.synthetic and is_production(cfg))


def get_evaluation(s: Session, cfg: dict, user_id: str, evaluation_id: str) -> dict:
    row = s.get(RiskEvaluation, evaluation_id)
    if row is None or row.user_id != user_id or not _visible(cfg, row):
        raise ApiError(404, "not_found", "Not found.")
    return _view(row)


def history(s: Session, cfg: dict, user_id: str, *, limit: int = 50) -> dict:
    rows = [r for r in s.scalars(select(RiskEvaluation).where(RiskEvaluation.user_id == user_id)
                                 .order_by(RiskEvaluation.evaluated_at, RiskEvaluation.id)).all() if _visible(cfg, r)]
    out, prev = [], None
    for r in rows:
        res = {(x["rule_id"], x["version"]): x for x in r.record["results"]}
        changes = []
        if prev is not None:
            for k, x in res.items():
                if k in prev and prev[k]["state"] != x["state"]:
                    changes.append({"rule_id": k[0], "version": k[1], "from": prev[k]["state"], "to": x["state"],
                                    "assessment": None})
        out.append({"evaluation_id": r.id, "evaluation_status": r.status, "evaluated_at": r.evaluated_at.isoformat(),
                    "as_of": r.record["as_of"], "mode": r.record["mode"], "demonstration": r.synthetic,
                    "demonstration_label": DEMO_LABEL if r.synthetic else None,
                    "results": [{"rule_id": x["rule_id"], "version": x["version"], "category": x["category"],
                                 "state": x["state"]} for x in r.record["results"]],
                    "critical_notice_count": len(r.record["critical_notices"]), "changes_from_previous": changes})
        prev = res
    return {"order": "oldest_first", "evaluations": out[-limit:],
            "note": "A change of state reflects new results or a changed rule. It is not an assessment of whether "
                    "your health improved or worsened."}


def reproduce(s: Session, cfg: dict, user_id: str, evaluation_id: str) -> dict:
    row = s.get(RiskEvaluation, evaluation_id)
    if row is None or row.user_id != user_id or not _visible(cfg, row):
        raise ApiError(404, "not_found", "Not found.")
    rec = row.record
    as_of = date.fromisoformat(rec["as_of"])
    checks = [checksum(sn["config"]) == sn["checksum"] for sn in rec["rule_snapshots"]]
    again = [engine.evaluate_rule(sn, rec["inputs"], rec["population_used"], as_of, rec["terminology_verified"])
             for sn in rec["rule_snapshots"]]
    return {"evaluation_id": row.id, "engine_version_stored": row.engine_version,
            "engine_version_now": engine.ENGINE_VERSION, "rule_checksums_verified": all(checks),
            "identical": all(checks) and again == rec["results"] and row.engine_version == engine.ENGINE_VERSION}


def readiness(s: Session, cfg: dict) -> dict:
    rules, refused, mode = active_rules(s, cfg)
    cats = []
    for c, label in RISK_CATEGORIES.items():
        mine = [r for r in rules if r.config["category"] == c]
        cats.append({"category": c, "label": label,
                     "status": "available" if mine else engine.UNAVAILABLE,
                     "rules": [f"{r.rule_id}@v{r.version}" for r in mine],
                     "catalogue_tests_available": CATEGORY_COVERAGE[c]["available"],
                     "not_in_catalogue": CATEGORY_COVERAGE[c]["not_in_catalogue"]})
    return {"environment": cfg["ENV_NAME"], "status": "available" if rules else engine.UNAVAILABLE, "mode": mode,
            "demonstration_label": DEMO_LABEL if mode == "demonstration" else None,
            "synthetic_rules_allowed": not is_production(cfg), "terminology_verified": terminology_verified(),
            "refused_configuration_codes": refused, "categories": cats, "note": PRODUCTION_NOTE}


def record_json(rec: RiskRuleRecord) -> dict:
    return {
        "id": rec.id, "rule_id": rec.rule_id, "version": rec.version, "category": rec.category,
        "synthetic": rec.synthetic, "status": rec.status, "checksum": rec.checksum,
        "effective_date": rec.effective_date.isoformat(),
        "expiry_date": rec.expiry_date.isoformat() if rec.expiry_date else None, "created_by": rec.created_by,
        "created_at": rec.created_at.isoformat(), "approver_user_id": rec.approver_user_id,
        "approver_name": rec.approver_name,
        "approval_date": rec.approval_date.isoformat() if rec.approval_date else None,
        "review_note": rec.review_note, "retired_at": rec.retired_at.isoformat() if rec.retired_at else None,
        "title": rec.config.get("title"), "clinical_references": rec.config.get("clinical_references"),
        "limitations": rec.config.get("limitations"), "config": rec.config,
    }


# ------------------------------------------------------------------ deletion and erasure
@labs.on_report_deletion
def on_report_deleted(s: Session, report) -> None:
    """Deleting a lab report deletes every risk evaluation that read any of its results."""
    ids = list(s.scalars(select(RiskEvaluationInput.evaluation_id)
                         .where(RiskEvaluationInput.report_id == report.id).distinct()))
    if ids:
        s.execute(delete(RiskEvaluationInput).where(RiskEvaluationInput.evaluation_id.in_(ids)))
        s.execute(delete(RiskEvaluation).where(RiskEvaluation.id.in_(ids), RiskEvaluation.user_id == report.user_id))


def _erase_all(s: Session, user_id: str) -> dict:
    s.execute(delete(RiskEvaluationInput).where(RiskEvaluationInput.user_id == user_id))
    n = s.execute(delete(RiskEvaluation).where(RiskEvaluation.user_id == user_id)).rowcount
    return {"risk_evaluations": n}


consent.on_withdraw("lab_report_processing")(_erase_all)
on_account_erasure(_erase_all)
