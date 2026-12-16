"""
Clinical rule registry operations and rule selection.

Workflow
  create_draft  admin (API) or operator (CLI): validated configuration -> status draft
  review        clinician only: approved | rejected, recorded with the clinician's account,
                name/qualification as entered, and timestamp. Approving a version retires
                any previously approved version of the same rule_id.
  retire        clinician or admin: approved -> retired (kept for reproducibility)

Selection (`applicable_rules`) uses only rows that are approved, effective, not
synthetic in production, and whose stored configuration still validates and
matches its checksum. Anything else is ignored and reported by `readiness`.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.db import utcnow
from ..labs.catalogue import get_catalogue
from .models import ClinicalRuleRecord
from .schema import RULE_KINDS, ClinicalRuleConfig, parse_config


class ClinicalConfigError(Exception):
    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def is_production(cfg: dict) -> bool:
    return cfg["ENV_NAME"] == "production"


def checksum(config: dict) -> str:
    return hashlib.sha256(json.dumps(config, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def create_draft(s: Session, cfg: dict, data: dict, *, actor_user_id: str | None) -> ClinicalRuleRecord:
    try:
        conf = parse_config(data)
    except ValueError as exc:
        raise ClinicalConfigError("invalid_configuration", _first_error(exc)) from exc
    if conf.synthetic and is_production(cfg):
        raise ClinicalConfigError("synthetic_rejected", "Synthetic test configurations are not accepted in production.")
    exists = s.scalar(
        select(ClinicalRuleRecord).where(
            ClinicalRuleRecord.rule_id == conf.rule_id, ClinicalRuleRecord.version == conf.version
        )
    )
    if exists is not None:
        raise ClinicalConfigError("version_exists", "This rule version already exists; use a new version number.", 409)
    stored = conf.model_dump(mode="json")
    rec = ClinicalRuleRecord(
        rule_id=conf.rule_id,
        version=conf.version,
        kind=conf.kind,
        test_id=conf.test_id,
        unit=conf.unit,
        synthetic=conf.synthetic,
        config=stored,
        checksum=checksum(stored),
        effective_date=conf.effective_date,
        status="draft",
        created_by=actor_user_id,
    )
    s.add(rec)
    s.flush()
    return rec


def _first_error(exc: Exception) -> str:
    errors = getattr(exc, "errors", None)
    if callable(errors):
        try:
            e = errors()[0]
            loc = ".".join(str(x) for x in e.get("loc", ()))
            return f"{loc}: {e.get('msg')}"[:300] if loc else str(e.get("msg"))[:300]
        except Exception:  # noqa: BLE001
            pass
    return str(exc)[:300]


def get_record(s: Session, rule_id: str, version: int) -> ClinicalRuleRecord:
    rec = s.scalar(
        select(ClinicalRuleRecord).where(ClinicalRuleRecord.rule_id == rule_id, ClinicalRuleRecord.version == version)
    )
    if rec is None:
        raise ClinicalConfigError("not_found", "Not found.", 404)
    return rec


def review(
    s: Session,
    cfg: dict,
    rule_id: str,
    version: int,
    decision: str,
    *,
    approver_user_id: str,
    approver_name: str,
    note: str | None = None,
) -> ClinicalRuleRecord:
    if decision not in ("approved", "rejected"):
        raise ClinicalConfigError("invalid_decision", "Decision must be approved or rejected.")
    rec = get_record(s, rule_id, version)
    if rec.status != "draft":
        raise ClinicalConfigError(
            "not_draft", f"Only draft configurations can be reviewed (this one is {rec.status}).", 409
        )
    if rec.created_by and rec.created_by == approver_user_id:
        raise ClinicalConfigError(
            "self_review_forbidden",
            "A configuration must be reviewed by someone other than the person who submitted it.",
            403,
        )
    if not approver_name or not approver_name.strip():
        raise ClinicalConfigError("approver_name_required", "Enter your name and qualification as the reviewer.")
    if decision == "approved":
        if rec.synthetic and is_production(cfg):
            raise ClinicalConfigError(
                "synthetic_rejected", "Synthetic test configurations cannot be approved in production."
            )
        _validated(rec)  # a stored configuration that no longer validates cannot be approved
        for prev in s.scalars(
            select(ClinicalRuleRecord).where(
                ClinicalRuleRecord.rule_id == rule_id, ClinicalRuleRecord.status == "approved"
            )
        ).all():
            prev.status, prev.retired_at, prev.retired_by = "retired", utcnow(), approver_user_id
    rec.status = decision
    rec.approver_user_id = approver_user_id
    rec.approver_name = approver_name
    rec.approval_date = utcnow()
    rec.review_note = note
    return rec


def retire(s: Session, rule_id: str, version: int, *, actor_user_id: str) -> ClinicalRuleRecord:
    rec = get_record(s, rule_id, version)
    if rec.status != "approved":
        raise ClinicalConfigError("not_approved", "Only approved configurations can be retired.", 409)
    rec.status, rec.retired_at, rec.retired_by = "retired", utcnow(), actor_user_id
    return rec


def _validated(rec: ClinicalRuleRecord) -> ClinicalRuleConfig:
    if checksum(rec.config) != rec.checksum:
        raise ClinicalConfigError("checksum_mismatch", "Stored configuration does not match its checksum.", 409)
    try:
        return ClinicalRuleConfig.model_validate(rec.config)
    except ValueError as exc:
        raise ClinicalConfigError("invalid_configuration", _first_error(exc), 409) from exc


@dataclass(frozen=True)
class ActiveRule:
    record_id: str
    rule_id: str
    version: int
    kind: str
    checksum: str
    approver_name: str
    approval_date: str
    config: ClinicalRuleConfig

    def snapshot(self) -> dict:
        return {
            "record_id": self.record_id,
            "rule_id": self.rule_id,
            "version": self.version,
            "kind": self.kind,
            "checksum": self.checksum,
            "approver_name": self.approver_name,
            "approval_date": self.approval_date,
            "config": self.config.model_dump(mode="json"),
        }


def active_rules(s: Session, cfg: dict, test_id: str, *, on: date | None = None) -> tuple[list[ActiveRule], list[str]]:
    """Approved, effective, usable rules for a test, plus codes for rows that were refused."""
    on = on or utcnow().date()
    from ..assurance.gates import release_problem  # Phase 9B: clinical release gates (production only)

    gate = release_problem(s, cfg, "lab_interpretation_rules")
    out, refused = [], []
    rows = s.scalars(
        select(ClinicalRuleRecord)
        .where(ClinicalRuleRecord.test_id == test_id, ClinicalRuleRecord.status == "approved")
        .order_by(ClinicalRuleRecord.rule_id, ClinicalRuleRecord.version)
    ).all()
    for rec in rows:
        if rec.synthetic and is_production(cfg):
            refused.append("synthetic_rule_refused_in_production")
            continue
        if gate:
            refused.append(gate)
            continue
        if not rec.approver_user_id or not rec.approver_name or rec.approval_date is None:
            refused.append("approval_record_incomplete")
            continue
        if rec.effective_date > on:
            refused.append("rule_not_yet_effective")
            continue
        try:
            conf = _validated(rec)
        except ClinicalConfigError as exc:
            refused.append(exc.code)
            continue
        out.append(
            ActiveRule(
                rec.id,
                rec.rule_id,
                rec.version,
                rec.kind,
                rec.checksum,
                rec.approver_name,
                rec.approval_date.isoformat(),
                conf,
            )
        )
    return out, refused


def record_json(rec: ClinicalRuleRecord) -> dict:
    return {
        "id": rec.id,
        "rule_id": rec.rule_id,
        "version": rec.version,
        "kind": rec.kind,
        "test_id": rec.test_id,
        "unit": rec.unit,
        "synthetic": rec.synthetic,
        "status": rec.status,
        "checksum": rec.checksum,
        "effective_date": rec.effective_date.isoformat(),
        "created_by": rec.created_by,
        "created_at": rec.created_at.isoformat(),
        "approver_user_id": rec.approver_user_id,
        "approver_name": rec.approver_name,
        "approval_date": rec.approval_date.isoformat() if rec.approval_date else None,
        "review_note": rec.review_note,
        "retired_at": rec.retired_at.isoformat() if rec.retired_at else None,
        "population": rec.config.get("population"),
        "source_references": rec.config.get("source_references"),
        "limitations": rec.config.get("limitations"),
        "config": rec.config,
    }


def readiness(s: Session, cfg: dict) -> dict:
    """Per catalogue test: which approved rule kinds are usable. Nothing here implies a safety screen passed."""
    tests = []
    for test in get_catalogue().tests.values():
        rules, refused = active_rules(s, cfg, test.id)
        kinds = {r.kind for r in rules}
        tests.append(
            {
                "test_id": test.id,
                "test_name": test.name,
                **{f"{k}_rules": sorted(f"{r.rule_id}@v{r.version}" for r in rules if r.kind == k) for k in RULE_KINDS},
                "critical_value_screening": "available"
                if "critical_value" in kinds
                else "clinical_configuration_unavailable",
                "borderline_interpretation": "available"
                if "borderline" in kinds
                else "clinical_configuration_unavailable",
                "refused": sorted(set(refused)),
            }
        )
    any_rules = any(t["critical_value_rules"] or t["borderline_rules"] for t in tests)
    return {
        "environment": cfg["ENV_NAME"],
        "synthetic_rules_allowed": not is_production(cfg),
        "approved_rules_available": any_rules,
        "tests": tests,
        "note": (
            "No clinical rules are shipped with this software. Reference-range comparisons use the range "
            "printed by the laboratory; borderline and critical-value interpretation needs approved rules."
        ),
    }
