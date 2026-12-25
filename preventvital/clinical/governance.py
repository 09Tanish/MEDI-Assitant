"""
The approval rules for every clinical configuration, in one place (PR 6; complete since audit package 6, AUD-01-008): lab
interpretation rules, Vital Score, health risk rules, preventive programs and their policy, cardiovascular models.
A rule added here applies to all of them. Medical texts are released by knowledge/content_policy.py with the same gates.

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
  or it no longer validates;
* in production one reviewer is never enough: two independent, verified reviewers must have approved exactly this version
  (assurance/dual_review.py), when it is marked as approved and at every use;
* in production nothing runs before every release gate of its capability has passed (assurance.gates).

Stored configurations are never edited in place: a change is a new version.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, object_session

from ..core.db import utcnow
from ..core.environment import is_production


class ClinicalConfigError(Exception):
    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def checksum(config: dict) -> str:
    return hashlib.sha256(json.dumps(config, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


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


@dataclass(frozen=True)
class Active:
    """One configuration that may run now, with the record of its approval."""
    record_id: str
    key_name: str
    key: str
    version: int
    checksum: str
    mode: str                   # approved | demonstration
    approver_name: str | None
    approval_date: str | None
    config: dict                # validated JSON form

    @property
    def rule_id(self) -> str:
        return self.key

    @property
    def formula_id(self) -> str:
        return self.key

    @property
    def demonstration(self) -> bool:
        return self.mode == "demonstration"

    def snapshot(self) -> dict:
        return {"record_id": self.record_id, self.key_name: self.key, "version": self.version, "checksum": self.checksum,
                "mode": self.mode, "approver_name": self.approver_name, "approval_date": self.approval_date,
                "config": self.config}


def _expiry(x) -> date | None:
    return getattr(x, "expiry_date", None)      # lab interpretation rules have no date of expiry


@dataclass(frozen=True)
class Registry:
    model: Any                      # SQLAlchemy model class
    key: str                        # identity column, e.g. "formula_id" or "rule_id"
    error: type[ClinicalConfigError]
    noun: str                       # "scoring configuration", "risk rule"
    parse: Callable[[dict], Any]    # import parser (rejects approval fields)
    validate: Callable[[dict], Any]  # stored-config validator (pydantic model_validate)
    single_active: bool = False     # True: at most one approved / demo row in the whole registry
    extra_columns: Callable[[Any], dict] | None = None  # parsed config -> additional column values; compared at every use
    capability: str | None = None   # the release gates that must have passed in production
    extra_problem: Callable[[Any], str | None] | None = None    # further reasons to refuse a row
    demonstrations: bool = True     # False: demonstration rows are never offered
    # Lab interpretation rules only: a synthetic rule may pass the review outside production, so that the workflow can be
    # shown and tested. Production refuses it when it is submitted, reviewed and used.
    synthetic_review: bool = False
    kind: str | None = None         # name for the two independent reviews (assurance/dual_review.py); without it: never in production
    item_type: str = "clinical_rule"    # the subject area that a reviewer's qualification must cover

    def __post_init__(self) -> None:
        if self.kind:
            from ..assurance import dual_review
            dual_review.register(self.kind, self.item_type, self.subject)

    def subject(self, s: Session, key: str, version: int | None):
        """One stored version, as two reviewers get to see it."""
        from ..assurance.dual_review import Subject
        q = select(self.model).where(self._col() == key)
        q = q.where(self.model.version == version) if version is not None else q.order_by(self.model.version.desc())
        rec = s.scalars(q.limit(1)).first()
        if rec is None or rec.synthetic:        # invented configurations are for tests; no clinician is asked about them
            return None
        return Subject(self.kind, key, rec.version, checksum(rec.config), f"{self.noun}: {key} v{rec.version}",
                       {"configuration": rec.config}, (rec.created_by,) if rec.created_by else ())

    def dual_problem(self, s: Session | None, cfg: dict, rec) -> str | None:
        """Production: two verified, independent reviewers approved exactly this configuration. One is never enough."""
        if not is_production(cfg):
            return None
        from ..assurance import dual_review
        return dual_review.problem(s, cfg, self.kind or "", getattr(rec, self.key), rec.version, checksum(rec.config))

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
        if (conf.effective_date, _expiry(conf)) != (rec.effective_date, _expiry(rec)):
            raise self.error("metadata_mismatch", "Stored dates do not match the stored configuration.", 409)
        if self.extra_columns and any(getattr(rec, k) != v for k, v in self.extra_columns(conf).items()):
            raise self.error("metadata_mismatch", "Stored columns do not match the stored configuration.", 409)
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
                         status="draft", created_by=actor_user_id,
                         **({"expiry_date": conf.expiry_date} if hasattr(self.model, "expiry_date") else {}),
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
            if rec.synthetic and is_production(cfg):
                raise self.error("synthetic_rejected", f"Synthetic {self.noun}s cannot be approved in production.")
            if rec.synthetic and not self.synthetic_review:
                raise self.error("synthetic_cannot_be_approved",
                                 f"Synthetic {self.noun}s are for demonstrations and tests only and can never be "
                                 "clinically approved.")
            conf = self.validated(rec)
            expiry = _expiry(conf)
            if expiry is not None and expiry <= utcnow().date():
                raise self.error("configuration_expired", "This configuration has already expired.", 409)
            if why := self.dual_problem(s, cfg, rec):
                raise self.error(why, "Two independent, verified reviewers have to approve exactly this version first.", 409)
            if is_production(cfg):
                from ..assurance import dual_review
                approver_name = dual_review.publisher_name(s, cfg, approver_user_id, self.item_type, approver_name)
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
    def approved_problem(self, cfg: dict, rec, on: date) -> str | None:
        """None if an approved row may run on `on`; otherwise the refusal code."""
        if rec.status != "approved":
            return "not_approved"
        if rec.synthetic and is_production(cfg):
            return "synthetic_configuration_refused_in_production"
        if rec.synthetic and not self.synthetic_review:
            return "synthetic_configuration_refused"  # synthetic can never be approved; the row was altered
        if not rec.approver_user_id or not rec.approver_name or rec.approval_date is None:
            return "approval_record_incomplete"
        if rec.created_by and rec.created_by == rec.approver_user_id:
            return "self_approval_refused"
        if rec.effective_date > on:
            return "configuration_not_yet_effective"
        expiry = _expiry(rec)
        if expiry is not None and expiry <= on:
            return "configuration_expired"
        try:
            self.validated(rec)
        except ClinicalConfigError as exc:
            return exc.code
        return self.dual_problem(object_session(rec), cfg, rec)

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

    def rows(self, s: Session, status: str, *where):
        return s.scalars(select(self.model).where(self.model.status == status, *where)
                         .order_by(self._col(), self.model.version)).all()

    def gate(self, s: Session, cfg: dict) -> str | None:
        """Clinical release gates (Phase 9B), production only. A registry without a capability never opens there."""
        from ..assurance.gates import release_problem
        if self.capability is None:
            return "unknown_capability" if is_production(cfg) else None
        return release_problem(s, cfg, self.capability)

    def _active(self, rec, mode: str) -> Active:
        approved = mode == "approved"
        return Active(rec.id, self.key, getattr(rec, self.key), rec.version, rec.checksum, mode,
                      rec.approver_name if approved else None, rec.approval_date.isoformat() if approved else None,
                      rec.config)

    def active(self, s: Session, cfg: dict, on: date | None = None, *where) -> tuple[list[Active], str | None, list[str]]:
        """(configurations, mode, refused): the only way for a clinical engine to get a configuration. Every usable approved
        row; when there are none, every usable demonstration row outside production. One version per key, and one row in
        all when `single_active` is set: two can only exist after somebody edited the database, and then none is used."""
        on = on or utcnow().date()
        gate = self.gate(s, cfg)
        refused: list[str] = []

        def usable(status: str, problem: Callable[[Any], str | None]) -> list:
            out = []
            for rec in self.rows(s, status, *where):
                code = problem(rec) or (self.extra_problem(rec) if self.extra_problem else None) or gate
                if code:
                    refused.append(code)
                else:
                    out.append(rec)
            return out

        approved = usable("approved", lambda rec: self.approved_problem(cfg, rec, on))
        if self.single_active and len(approved) > 1:
            return [], None, sorted({*refused, "multiple_approved_configurations"})
        keys = [getattr(r, self.key) for r in approved]
        if len(set(keys)) < len(keys):
            refused.append("multiple_approved_versions")
            approved = [r for r in approved if keys.count(getattr(r, self.key)) == 1]
        if approved:
            return [self._active(r, "approved") for r in approved], "approved", sorted(set(refused))
        demos = usable("demo_active", lambda rec: self.demo_problem(cfg, rec)) if self.demonstrations else []
        if self.single_active and len(demos) > 1:
            return [], None, sorted({*refused, "multiple_demonstration_configurations"})
        return [self._active(r, "demonstration") for r in demos], ("demonstration" if demos else None), sorted(set(refused))
