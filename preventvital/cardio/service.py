"""Cardiovascular model approvals through the shared clinical governance workflow (Phase 23, CR-13).

An approval request names one registry model, the sha256 of its registry entry and of the coefficients file, the
population it is approved for and an intended use. It is imported as a draft and reviewed by a clinician who did not
submit it (clinical.governance.Registry). At use time an approval is refused if:
* the shared governance checks fail (synthetic, incomplete approval, expired, checksum or metadata mismatch);
* the registry entry or coefficients changed since approval (hash mismatch);
* the model has personal-use blockers (blocked source, unverified reference or eligibility, not a personal model);
* the capability release gates are not met (production).
There is no demonstration mode: an unapproved cardiovascular estimate is never shown, in any environment.
"""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..clinical.governance import Registry
from ..clinical.service import ClinicalConfigError
from ..core.db import utcnow
from . import equations, registry
from .models import CardioModelApproval

FORBIDDEN_KEYS = {"review_status", "status", "approver", "approved_by", "approver_name", "approval_date", "reviewer",
                  "approved", "approving_clinician", "checksum"}


class CardioConfigError(ClinicalConfigError):
    pass


class CardioApprovalConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model_id: str = Field(min_length=3, max_length=80)
    version: int = Field(ge=1)
    synthetic: bool = False
    effective_date: date
    expiry_date: date | None = None
    registry_entry_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    coefficients_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    approved_population: str = Field(min_length=10, max_length=500)
    intended_use: Literal["clinician_reviewed_display_with_limitations"]
    evidence_summary: str = Field(min_length=20, max_length=2000)

    @model_validator(mode="after")
    def _check(self):
        if self.synthetic != self.model_id.startswith("synthetic-"):
            raise ValueError("synthetic approvals (and only they) must use a model_id starting 'synthetic-'")
        if not self.synthetic and self.model_id not in registry.models():
            raise ValueError(f"unknown registry model {self.model_id!r}")
        if self.expiry_date is not None and self.expiry_date <= self.effective_date:
            raise ValueError("expiry_date must be after effective_date")
        return self


def parse_config(data: dict) -> CardioApprovalConfig:
    if not isinstance(data, dict):
        raise ValueError("configuration must be a JSON object")
    bad = FORBIDDEN_KEYS & set(data)
    if bad:
        raise ValueError(f"approval fields cannot be imported ({', '.join(sorted(bad))}); approval is recorded only "
                         "by the clinician review workflow")
    return CardioApprovalConfig.model_validate(data)


REGISTRY = Registry(model=CardioModelApproval, key="model_id", error=CardioConfigError,
                    noun="cardiovascular model approval", parse=parse_config,
                    validate=CardioApprovalConfig.model_validate, single_active=False)


def _extra_problem(rec: CardioModelApproval) -> str | None:
    m = registry.models().get(rec.model_id)
    if m is None:
        return "model_not_in_registry"
    if rec.config.get("registry_entry_sha256") != registry.entry_sha256(rec.model_id):
        return "registry_entry_changed_since_approval"
    if rec.config.get("coefficients_sha256") != equations.coefficients_sha256():
        return "coefficients_changed_since_approval"
    blockers = registry.personal_use_blockers(m)
    return "+".join(blockers) if blockers else None


CAPABILITY = "cardiovascular_model_estimate"


def capability_gate_problem(s: Session, cfg: dict) -> str | None:
    """Release gates for the capability (assurance registry): refused in production until every gate has passed."""
    from ..assurance.gates import release_problem
    return release_problem(s, cfg, CAPABILITY)


def approved_models(s: Session, cfg: dict, on: date | None = None) -> tuple[dict[str, CardioModelApproval], list[str]]:
    """model_id -> usable approved row. Demonstration rows are never used for cardiovascular models."""
    rows, mode, refused = REGISTRY.active_rows(s, cfg, on or utcnow().date(), _extra_problem)
    if mode != "approved":
        return {}, refused
    gate = capability_gate_problem(s, cfg)
    if gate:
        return {}, sorted(set(refused + [gate]))
    return {r.model_id: r for r in rows}, refused


def create_draft(s: Session, cfg: dict, data: dict, *, actor_user_id: str | None) -> CardioModelApproval:
    return REGISTRY.create_draft(s, cfg, data, actor_user_id=actor_user_id)


def review(s: Session, cfg: dict, model_id: str, version: int, decision: str, *, approver_user_id: str,
           approver_name: str, note: str | None = None) -> CardioModelApproval:
    return REGISTRY.review(s, cfg, model_id, version, decision, approver_user_id=approver_user_id,
                           approver_name=approver_name, note=note)


def record_json(rec: CardioModelApproval) -> dict:
    return {"id": rec.id, "model_id": rec.model_id, "version": rec.version, "synthetic": rec.synthetic,
            "status": rec.status, "effective_date": rec.effective_date.isoformat(),
            "expiry_date": rec.expiry_date.isoformat() if rec.expiry_date else None,
            "approver_name": rec.approver_name,
            "approval_date": rec.approval_date.isoformat() if rec.approval_date else None,
            "config": rec.config}


def list_records(s: Session) -> list[dict]:
    q = select(CardioModelApproval).order_by(CardioModelApproval.model_id, CardioModelApproval.version)
    return [record_json(r) for r in s.scalars(q).all()]
