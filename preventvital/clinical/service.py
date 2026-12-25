"""
Clinical rule registry operations and rule selection.

Workflow
  create_draft  admin (API) or operator (CLI): validated configuration -> status draft
  review        clinician only: approved | rejected, recorded with the clinician's account,
                name/qualification as entered, and timestamp. Approving a version retires
                any previously approved version of the same rule_id.
  retire        clinician or admin: approved -> retired (kept for reproducibility)

The rules for approval and use are those of every clinical configuration (governance.py).
A refused row is reported by `readiness`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sqlalchemy.orm import Session

from ..core.environment import is_production
from ..labs.catalogue import get_catalogue
from .governance import ClinicalConfigError, Registry, checksum
from .models import ClinicalRuleRecord
from .schema import RULE_KINDS, ClinicalRuleConfig, parse_config

__all__ = ["ClinicalConfigError", "checksum"]


REGISTRY = Registry(model=ClinicalRuleRecord, key="rule_id", error=ClinicalConfigError, noun="test configuration",
                    parse=parse_config, validate=ClinicalRuleConfig.model_validate, capability="lab_interpretation_rules",
                    kind="clinical_rule", item_type="clinical_rule",
                    extra_columns=lambda conf: {"kind": conf.kind, "test_id": conf.test_id, "unit": conf.unit},
                    demonstrations=False, synthetic_review=True)


def create_draft(s: Session, cfg: dict, data: dict, *, actor_user_id: str | None) -> ClinicalRuleRecord:
    return REGISTRY.create_draft(s, cfg, data, actor_user_id=actor_user_id)


def get_record(s: Session, rule_id: str, version: int) -> ClinicalRuleRecord:
    return REGISTRY.get(s, rule_id, version)


def review(s: Session, cfg: dict, rule_id: str, version: int, decision: str, *, approver_user_id: str, approver_name: str,
           note: str | None = None) -> ClinicalRuleRecord:
    return REGISTRY.review(s, cfg, rule_id, version, decision, approver_user_id=approver_user_id,
                           approver_name=approver_name, note=note)


def retire(s: Session, rule_id: str, version: int, *, actor_user_id: str) -> ClinicalRuleRecord:
    return REGISTRY.retire(s, rule_id, version, actor_user_id=actor_user_id)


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


# Codes of this interface since PR 4, kept for its clients.
_CODES = {"configuration_not_yet_effective": "rule_not_yet_effective",
          "synthetic_configuration_refused_in_production": "synthetic_rule_refused_in_production"}


def active_rules(s: Session, cfg: dict, test_id: str, *, on: date | None = None) -> tuple[list[ActiveRule], list[str]]:
    """Approved, effective, usable rules for a test, plus codes for rows that were refused."""
    rows, _mode, refused = REGISTRY.active(s, cfg, on, ClinicalRuleRecord.test_id == test_id)
    return [ActiveRule(r.record_id, r.key, r.version, r.config["kind"], r.checksum, r.approver_name or "", r.approval_date or "",
                       ClinicalRuleConfig.model_validate(r.config)) for r in rows], [_CODES.get(c, c) for c in refused]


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
