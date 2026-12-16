"""
Shared clinical-configuration governance (PR 6), used by the Vital Score (PR 5) and the
Health Risk Engine (PR 6). PR 4 clinical rules keep their original implementation.

A `Registry` wraps one SQLAlchemy model that has the governance columns
(<key>, version, synthetic, config, checksum, effective_date, expiry_date, status,
created_by, created_at, approver_user_id, approver_name, approval_date, review_note,
retired_at, retired_by) and enforces the same rules everywhere:

* drafts only on import: approval information cannot be imported (the schemas reject it);
* review by a clinician account that is not the submitter, with a name and qualification;
* synthetic configurations can never be approved, are refused in production, and may only be
  "demo_active" outside production (set by an operator, recording no approver);
* approving retires the previous approved version (of the same key, or of every key when
  `single_active` is set), so old versions stay stored and auditable;
* at use time an approved row is refused if it is synthetic, its approval record is incomplete
  or self-approved, it is not yet effective or has expired, its checksum or metadata do not match,
  or it no longer validates.

Stored configurations are never edited in place: a change is a new version.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.db import utcnow
from .service import ClinicalConfigError, _first_error, checksum, is_production


@dataclass(frozen=True)
class Registry:
    model: Any                      # SQLAlchemy model class
    key: str                        # identity column, e.g. "formula_id" or "rule_id"
    error: type[ClinicalConfigError]
    noun: str                       # "scoring configuration", "risk rule"
    parse: Callable[[dict], Any]    # import parser (rejects approval fields)
    validate: Callable[[dict], Any]  # stored-config validator (pydantic model_validate)
    single_active: bool = False     # True: at most one approved / demo row in the whole registry
    extra_columns: Callable[[Any], dict] | None = None  # parsed config -> additional column values

    # ------------------------------------------------------------------ helpers
    def _col(self):
        return getattr(self.model, self.key)

    def get(self, s: Session, key: str, version: int):
        rec = s.scalar(select(self.model).where(self._col() == key, self.model.version == version))
        if rec is None:
            raise self.error("not_found", "Not found.", 404)
        return rec

    def validated(self, rec):
        if checksum(rec.config) != rec.checksum:
            raise self.error("checksum_mismatch", "Stored configuration does not match its checksum.", 409)
        try:
            conf = self.validate(rec.config)
        except ValueError as exc:
            raise self.error("invalid_configuration", _first_error(exc), 409) from exc
        if (getattr(conf, self.key), conf.version, conf.synthetic) != (getattr(rec, self.key), rec.version,
                                                                         rec.synthetic):
            raise self.error("metadata_mismatch", "Stored columns do not match the stored configuration.", 409)
        if conf.effective_date != rec.effective_date or conf.expiry_date != rec.expiry_date:
            raise self.error("metadata_mismatch", "Stored dates do not match the stored configuration.", 409)
        return conf

    def _peers(self, s: Session, rec, status: str):
        q = select(self.model).where(self.model.status == status, self.model.id != rec.id)
        if not self.single_active:
            q = q.where(self._col() == getattr(rec, self.key))
        return s.scalars(q).all()

    # ------------------------------------------------------------------ workflow
    def create_draft(self, s: Session, cfg: dict, data: dict, *, actor_user_id: str | None):
        try:
            conf = self.parse(data)
        except ValueError as exc:
            raise self.error("invalid_configuration", _first_error(exc)) from exc
        if conf.synthetic and is_production(cfg):
            raise self.error("synthetic_rejected", f"Synthetic {self.noun}s are not accepted in production.")
        key = getattr(conf, self.key)
        if s.scalar(select(self.model).where(self._col() == key, self.model.version == conf.version)) is not None:
            raise self.error("version_exists", f"This {self.noun} version already exists; use a new version number.",
                             409)
        stored = conf.model_dump(mode="json")
        rec = self.model(**{self.key: key}, version=conf.version, synthetic=conf.synthetic, config=stored,
                         checksum=checksum(stored), effective_date=conf.effective_date,
                         expiry_date=conf.expiry_date, status="draft", created_by=actor_user_id,
                         **(self.extra_columns(conf) if self.extra_columns else {}))
        s.add(rec)
        s.flush()
        return rec

    def review(self, s: Session, cfg: dict, key: str, version: int, decision: str, *, approver_user_id: str,
               approver_name: str, note: str | None = None):
        if decision not in ("approved", "rejected"):
            raise self.error("invalid_decision", "Decision must be approved or rejected.")
        rec = self.get(s, key, version)
        if rec.status != "draft":
            raise self.error("not_draft", f"Only draft configurations can be reviewed (this one is {rec.status}).",
                             409)
        if rec.created_by and rec.created_by == approver_user_id:
            raise self.error("self_review_forbidden",
                             "A configuration must be reviewed by someone other than the person who submitted it.",
                             403)
        if not approver_name or not approver_name.strip():
            raise self.error("approver_name_required", "Enter your name and qualification as the reviewer.")
        if decision == "approved":
            if rec.synthetic:
                raise self.error("synthetic_cannot_be_approved",
                                 f"Synthetic {self.noun}s are for demonstrations and tests only and can never be "
                                 "clinically approved.")
            conf = self.validated(rec)
            if conf.expiry_date is not None and conf.expiry_date <= utcnow().date():
                raise self.error("configuration_expired", "This configuration has already expired.", 409)
            for prev in self._peers(s, rec, "approved"):
                prev.status, prev.retired_at, prev.retired_by = "retired", utcnow(), approver_user_id
        rec.status = decision
        rec.approver_user_id = approver_user_id
        rec.approver_name = approver_name.strip()
        rec.approval_date = utcnow()
        rec.review_note = note
        return rec

    def retire(self, s: Session, key: str, version: int, *, actor_user_id: str | None):
        rec = self.get(s, key, version)
        if rec.status not in ("approved", "demo_active"):
            raise self.error("not_active", "Only approved or demonstration-active configurations can be retired.",
                             409)
        rec.status, rec.retired_at, rec.retired_by = "retired", utcnow(), actor_user_id
        return rec

    def demo_activate(self, s: Session, cfg: dict, key: str, version: int):
        if is_production(cfg):
            raise self.error("demo_forbidden_in_production",
                             "Demonstration configurations are never available in production.", 403)
        rec = self.get(s, key, version)
        if not rec.synthetic:
            raise self.error("not_synthetic", "Only synthetic configurations can be activated for demonstration; "
                                              "real configurations need clinician approval.", 409)
        if rec.status not in ("draft", "retired"):
            raise self.error("invalid_status", f"Cannot activate a {rec.status} configuration for demonstration.",
                             409)
        self.validated(rec)
        for prev in self._peers(s, rec, "demo_active"):
            prev.status, prev.retired_at = "retired", utcnow()
        rec.status = "demo_active"
        return rec

    # ------------------------------------------------------------------ use-time checks
    def approved_problem(self, rec, on: date) -> str | None:
        """None if an approved row may run on `on`; otherwise the refusal code."""
        if rec.status != "approved":
            return "not_approved"
        if rec.synthetic:
            return "synthetic_configuration_refused"  # synthetic can never be approved; the row was altered
        if not rec.approver_user_id or not rec.approver_name or rec.approval_date is None:
            return "approval_record_incomplete"
        if rec.created_by and rec.created_by == rec.approver_user_id:
            return "self_approval_refused"
        if rec.effective_date > on:
            return "configuration_not_yet_effective"
        if rec.expiry_date is not None and rec.expiry_date <= on:
            return "configuration_expired"
        try:
            self.validated(rec)
        except ClinicalConfigError as exc:
            return exc.code
        return None

    def demo_problem(self, cfg: dict, rec) -> str | None:
        if is_production(cfg):
            return "synthetic_configuration_refused_in_production"
        if not rec.synthetic:
            return "demo_status_on_real_configuration"
        try:
            self.validated(rec)
        except ClinicalConfigError as exc:
            return exc.code
        return None

    def rows(self, s: Session, status: str):
        return s.scalars(select(self.model).where(self.model.status == status)
                         .order_by(self._col(), self.model.version)).all()

    def active_rows(self, s: Session, cfg: dict, on: date, extra_problem: Callable[[Any], str | None] | None = None):
        """(rows, mode, refused): every usable approved row (one version per key); if there are none, every usable
        demonstration row outside production. Mode is "approved", "demonstration" or None."""
        refused: list[str] = []
        by_key: dict[str, list] = {}
        for rec in self.rows(s, "approved"):
            code = self.approved_problem(rec, on) or (extra_problem(rec) if extra_problem else None)
            if code:
                refused.append(code)
                continue
            by_key.setdefault(getattr(rec, self.key), []).append(rec)
        usable = []
        for versions in by_key.values():
            if len(versions) > 1:
                refused.append("multiple_approved_versions")  # only possible by editing the database
                continue
            usable.extend(versions)
        if usable:
            return usable, "approved", sorted(set(refused))
        demos = []
        for rec in self.rows(s, "demo_active"):
            code = self.demo_problem(cfg, rec) or (extra_problem(rec) if extra_problem else None)
            if code:
                refused.append(code)
                continue
            demos.append(rec)
        return demos, ("demonstration" if demos else None), sorted(set(refused))
