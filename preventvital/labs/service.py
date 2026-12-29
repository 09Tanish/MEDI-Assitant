"""
Lab report workflow: upload -> processing -> review -> correction -> confirmation -> deletion.

State machine (LabReport.status):
    uploaded -> processing -> review_required -> confirmed
                         \\-> failed
    any state -> deleted (tombstone: encrypted fields cleared, observations and file removed)

Rules enforced here:
  * lab_report_processing AND health_data_storage consent are required to upload, process,
    view, correct or confirm. Deleting never needs consent.
  * Raw extracted values are never modified. Corrections are stored separately and every
    change is recorded as a LabRevision.
  * Confirmation requires a sample date, at least one included observation and no blocking
    warning on any included observation. An unsure value (highlighted by the reader or by a current
    warning) must also be corrected, compared with the report or set aside (UX-03). Only confirmed observations are returned by
    `confirmed_history`, which is the only interface later engines may use.
  * A line with a number that was not read is never dropped without a sign: the report cannot be confirmed until the
    person has added the result or marked the line as holding none (audit package 3). A typed result keeps the source
    `user_entered` for good.
  * Nothing here classifies values as normal/abnormal. `printed_flag` is the lab's own flag.
  * No report content is logged or audited; audit details are ids, counts and codes only.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
from collections.abc import Callable
from datetime import date
from typing import Any

from flask import current_app
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..consent import service as consent
from ..core import audit, release
from ..core.db import get_db, utcnow
from ..core.errors import ApiError
from ..core.filestore import DatabaseFileStore, EncryptedFileStore, StorageUnavailable, open_store
from ..privacy import ledger
from ..privacy.erasure import on_account_erasure
from .catalogue import get_catalogue
from .docintel.confidence import FIELD_OF_WARNING
from .files import UploadRejected, inspect_upload
from .models import LabExtractionJob, LabObservation, LabReport, LabRevision
from .normalize import (
    REPORT_WARNINGS,
    WARNINGS,
    ObservationResult,
    blocking,
    cross_check,
    normalize,
    report_warnings,
)
from .pipeline import EXTRACTOR_VERSION, run_extraction
from .schemas import (USER_ENTERED, ConfirmedObservation, MetadataCorrection, ObservationAddition,
                      ObservationCorrection, RawObservation, ReportMetadata, UnreadLinesCheck)
from .textract import ExtractionFailed

log = logging.getLogger(__name__)

REQUIRED_CONSENTS = ("health_data_storage", "lab_report_processing")
EDITABLE_STATES = ("review_required",)
FAILURE_MESSAGES = {
    "ocr_unavailable": "Text recognition is not available on this server, so scanned pages and photos cannot be read.",
    "ocr_timeout": "Reading the report took too long. Try a clearer or smaller file.",
    "text_unrecoverable": "No readable text could be recovered. Try a clearer scan or the original PDF.",
    "no_results_found": "Text was read, but no test results could be identified. You can delete this report.",
    "extraction_error": "The report could not be processed.",
    # Phase 21
    "image_too_blurry": "The photo is too blurred to read reliably. Hold the phone still, tap to focus and take it "
                        "again, or upload the original PDF.",
    "not_a_document_image": "This image does not look like a photo or scan of a report page.",
    "not_a_lab_report": "No laboratory results could be read from this document. If it is a laboratory report, its "
                        "layout is not supported yet. You can delete it.",
    "processing_timeout": "Reading the report took too long. Try a clearer or smaller file.",
    # Phase 21B asynchronous processing
    "cancelled": "Reading was cancelled. Nothing was extracted. You can try again or delete the report.",
    "worker_lost": "Reading was interrupted. Nothing was extracted. You can try again.",
}
CORRECTABLE = ("test_id", "printed_name", "value", "unit", "reference_range")
_RAW_FIELD = {"printed_name": "printed_name", "value": "value_text", "unit": "unit_text",
              "reference_range": "reference_range_text"}


# ------------------------------------------------------------------ helpers
def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


def file_store(cfg: dict | None = None) -> EncryptedFileStore | DatabaseFileStore:
    cfg = cfg or _cfg()
    store = open_store(cfg, get_db() if cfg.get("LAB_FILE_STORE") == "database" else None)
    if store is None:
        raise ApiError(503, "labs_unavailable", "Lab report storage is not configured on this server.")
    return store


def missing_consents(s: Session, user_id: str) -> list[str]:
    return [p for p in REQUIRED_CONSENTS if not consent.has_consent(s, user_id, p)]


def require_consents(s: Session, user_id: str) -> None:
    missing = missing_consents(s, user_id)
    if missing:
        audit.record("lab.consent_missing", "denied", actor_user_id=user_id, details={"missing_consents": missing})
        raise ApiError(403, "consent_required",
                       "Consent to store health information and to process lab reports is required.",
                       missing_consents=missing)


def _content_hmac(data: bytes) -> str:
    key = hashlib.sha256(b"preventvital-lab-content:" + str(current_app.secret_key).encode()).digest()
    return hmac.new(key, data, hashlib.sha256).hexdigest()


def _upload_key_hmac(user_id: str, key: str) -> str:
    """Keyed hash of a client Idempotency-Key, scoped to the user; the key itself is never stored."""
    k = hashlib.sha256(b"preventvital-lab-upload-key:" + str(current_app.secret_key).encode()).digest()
    return hmac.new(k, f"{user_id}:{key}".encode(), hashlib.sha256).hexdigest()


def report_for_upload_key(s: Session, user_id: str, key: str) -> LabReport | None:
    return s.scalar(select(LabReport).where(LabReport.user_id == user_id,
                                            LabReport.upload_key_hmac == _upload_key_hmac(user_id, key),
                                            LabReport.status != "deleted"))


def processing_json(s: Session, report: LabReport) -> dict | None:
    """Phase 21B job status for the owner: state, attempt and whether trying again is possible. No content."""
    from . import jobs
    job = jobs.latest_job(s, report.id)
    if job is None:
        return None
    cfg = _cfg()
    used = jobs.attempts_used(s, report.id)
    return {"job_status": job.status, "attempt": job.attempt, "max_attempts": int(cfg["LAB_MAX_ATTEMPTS"]),
            "cancel_requested": job.cancel_requested_at is not None,
            "can_cancel": job.status in jobs.ACTIVE and report.status in ("uploaded", "processing"),
            "can_retry": report.status == "failed" and report.error_code in jobs.RETRYABLE
            and used < int(cfg["LAB_MAX_ATTEMPTS"]) and bool(report.storage_key),
            "queued_at": job.created_at.isoformat(),
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "finished_at": job.finished_at.isoformat() if job.finished_at else None}


def after_commit(s: Session, fn) -> None:
    """Run `fn()` once the current transaction commits; drop it on rollback.

    Used for audit events (written in their own session, which on SQLite must not run while
    this session holds the write lock) and for removing stored files only after the database
    change that released them is durable."""
    queue = s.info.get("lab_after_commit")
    if queue is None:
        queue = s.info["lab_after_commit"] = []
        from sqlalchemy import event

        def _commit(sess):
            for task in sess.info.pop("lab_after_commit", []):
                try:
                    task()
                except Exception:  # noqa: BLE001 - logged without report content
                    log.exception("post-commit lab task failed")

        def _rollback(sess, _previous):
            sess.info.pop("lab_after_commit", None)

        event.listen(s, "after_commit", _commit, once=True)
        event.listen(s, "after_soft_rollback", _rollback, once=True)
    queue.append(fn)


def _audit(s: Session, action: str, outcome: str = "success", **kwargs) -> None:
    after_commit(s, lambda: audit.record(action, outcome, **kwargs))


def _delete_files_after_commit(s: Session, keys: list[str], store: EncryptedFileStore | DatabaseFileStore) -> None:
    for key in keys:
        if key:
            after_commit(s, lambda k=key: store.delete(k))


# ------------------------------------------------------------- effective views
def effective_metadata(report: LabReport) -> dict:
    meta = dict(report.metadata_raw or {})
    for key, value in (report.metadata_user or {}).items():
        meta[key] = value
        if key == "sample_date":
            meta["sample_date_assumed_day_first"] = False
    return meta


def _report_warning_codes(report: LabReport) -> list[str]:
    meta = effective_metadata(report)
    parsed = ReportMetadata.model_validate({
        "lab_name": meta.get("lab_name"), "patient_name": meta.get("patient_name"),
        "sample_date": date.fromisoformat(meta["sample_date"]) if meta.get("sample_date") else None,
        "sample_date_assumed_day_first": bool(meta.get("sample_date_assumed_day_first"))})
    codes = report_warnings(parsed)
    # Phase 21: document-level findings (pages, image quality) come from the extraction and are kept on every refresh
    for code in (report.analysis or {}).get("report_warnings") or []:
        if code in REPORT_WARNINGS and code not in codes:
            codes.append(code)
    unread = unread_state(report)
    if not unread["checked"]:
        codes.append("unread_lines_not_checked")
    elif unread["open"]:
        codes.append("unread_lines")
    return codes


def unread_state(report: LabReport) -> dict:
    """Lines the reader did not use, and what the person decided about each (audit package 3, AUD-03-001)."""
    found = (report.analysis or {}).get("unread_lines")
    if found is None:     # legacy extractor, or a report read before this check existed
        return {"checked": False, "lines": [], "total": 0, "not_shown": 0, "open": 0, "pictures": []}
    settled = found.get("settled") or {}
    lines = [{**ln, "decision": settled.get(ln["id"])} for ln in found.get("lines") or []]
    not_shown = max(found.get("total", len(lines)) - len(lines), 0)
    waiting = sum(ln["decision"] is None for ln in lines) + (0 if found.get("rest_checked") else not_shown)
    return {"checked": True, "lines": lines, "total": len(lines) + not_shown, "not_shown": not_shown, "open": waiting,
            "pictures": found.get("pictures") or []}


def _settle_lines(report: LabReport, line_ids: list[str], decision: str, *, rest: bool = False) -> dict:
    """Record a decision for unread lines (a new object: the encrypted column does not track changes inside it)."""
    found = dict((report.analysis or {}).get("unread_lines") or {})
    known = {ln["id"] for ln in found.get("lines") or []}
    unknown = [i for i in line_ids if i not in known]
    if unknown:
        raise ApiError(400, "unknown_line", "That line does not belong to this report.", fields=["line_ids"])
    settled = dict(found.get("settled") or {})
    new = {i: decision for i in line_ids if settled.get(i) not in (decision, "added")}
    found["settled"] = {**settled, **new}
    if rest:
        found["rest_checked"] = True
    report.analysis = {**(report.analysis or {}), "unread_lines": found}
    return new


# Phase 21: which correction field settles which uncertain field of the extraction evidence
_FIELD_OF_CORRECTION = {"value": "value", "unit": "unit", "reference_range": "reference_range",
                        "printed_name": "test", "test_id": "test"}


def settled_fields(obs: LabObservation) -> set[str]:
    """Fields the user has corrected or explicitly verified against the source region."""
    user = obs.user_values or {}
    done = {_FIELD_OF_CORRECTION[f] for f in user if f in _FIELD_OF_CORRECTION}
    return done | set(user.get("verified_fields") or [])


def open_uncertain_fields(obs: LabObservation) -> list[str]:
    """Highlighted fields not yet corrected or verified (display only)."""
    ev = obs.evidence or {}
    return sorted(set(ev.get("uncertain_fields") or []) - settled_fields(obs))


def open_required_fields(obs: LabObservation) -> list[str]:
    """Fields that must still be corrected or verified before the report can be confirmed."""
    ev = obs.evidence or {}
    return sorted(set(ev.get("required_fields") or []) - settled_fields(obs))


def unsure_fields(obs: LabObservation) -> list[str]:
    """UX-03: every highlighted field the person has not yet corrected or compared with the report, whether or not the
    extraction made it mandatory. A result the person typed was never read by the software, so it has none."""
    if (obs.raw or {}).get("source") == USER_ENTERED:
        return []
    found = set((obs.evidence or {}).get("uncertain_fields") or [])
    found |= {FIELD_OF_WARNING[w] for w in obs.warnings or [] if w in FIELD_OF_WARNING}
    return sorted(found - settled_fields(obs))


def _effective_result(obs: LabObservation, cfg: dict) -> ObservationResult:
    """Normalise the raw observation with the user's corrections applied on top (raw itself is untouched).

    Extraction-time findings that normalisation cannot recompute from the raw text (OCR confusables, engine
    disagreement, table association, page quarantine) are kept in `evidence.field_warnings` and re-applied here
    until the user corrects or explicitly verifies the field they concern. Any uncertain field that is still open
    adds the blocking `needs_verification` warning (OCR-12: confidence never bypasses confirmation)."""
    raw = dict(obs.raw)
    user = obs.user_values or {}
    for field, raw_field in _RAW_FIELD.items():
        if field in user:
            raw[raw_field] = user[field]
    if any(f in user for f in _RAW_FIELD) or "test_id" in user or user.get("verified_fields"):
        raw["line_confidence"] = 1.0  # the user has checked this row against the report
    override = None
    if "test_id" in user:  # a user choice; None means "not a catalogue test" (kept, never scored)
        override = user["test_id"] or "__unmapped__"
    result = normalize(RawObservation.model_validate(raw), test_override=override,
                       low_confidence=cfg["LAB_LOW_CONFIDENCE"])
    ev = obs.evidence or {}
    if ev:
        settled = settled_fields(obs)
        extra = [code for code, field in (ev.get("field_warnings") or {}).items()
                 if field not in settled and code not in result.warnings]
        if open_required_fields(obs):
            extra.append("needs_verification")
        if extra:
            result = ObservationResult(raw=result.raw, normalized=result.normalized,
                                       warnings=list(result.warnings) + extra, confidence=result.confidence)
    return result


def refresh_report(report: LabReport, cfg: dict) -> None:
    """Recompute warnings for every observation (with corrections) and for the report."""
    active = [o for o in report.observations if o.status != "rejected"]
    # Paired by position, not keyed by id: observations created during processing have no id until the session
    # flushes, and keying by id made every new row share one result (Phase 21 finding).
    results = [_effective_result(o, cfg) for o in active]
    cross_check(results)
    for o, r in zip(active, results, strict=True):
        o.warnings, o.confidence = r.warnings, r.confidence
    report.warnings = _report_warning_codes(report)


def observation_json(obs: LabObservation, cfg: dict) -> dict:
    eff = _effective_result(obs, cfg)
    n = eff.normalized
    return {
        "id": obs.id, "position": obs.position, "status": obs.status, "source_page": obs.source_page,
        "raw": obs.raw,                                    # exactly as extracted, for comparison with the source
        "corrections": obs.user_values or {},
        "effective": n.model_dump(mode="json"),            # raw + corrections, normalised
        "confirmed": obs.confirmed,
        "warnings": _warnings_json(obs.warnings or []),
        "blocking_warnings": blocking(obs.warnings or []),
        "confidence": obs.confidence, "scorable": obs.scorable,
        "provenance": provenance_json(obs),
        "unsure_fields": unsure_fields(obs),
    }


def provenance_json(obs: LabObservation) -> dict | None:
    """Where the observation came from, for highlighting the source region. No image data, no URLs."""
    ev = obs.evidence
    if not ev:
        return None
    cells = {k: {"text": v.get("text"), "bbox": v.get("bbox")} for k, v in (ev.get("cells") or {}).items()}
    return {
        "page": ev.get("page"), "bbox": ev.get("bbox"), "coordinate_space": ev.get("coordinate_space"),
        "page_size": ev.get("page_size"), "cells": cells, "route": ev.get("route"), "engine": ev.get("engine"),
        "association": ev.get("association"), "identity": ev.get("identity"),
        "range_structure": ev.get("range_structure"), "method": ev.get("method"), "specimen": ev.get("specimen"),
        "confidence": {"components": ev.get("components") or {}, "calibrated": bool(ev.get("calibrated"))},
        "uncertain_fields": ev.get("uncertain_fields") or [],
        "open_uncertain_fields": open_uncertain_fields(obs),
        "required_fields": ev.get("required_fields") or [],
        "open_required_fields": open_required_fields(obs),
        "verified_fields": sorted((obs.user_values or {}).get("verified_fields") or []),
        "quarantined": bool(ev.get("quarantined")),
    }


def _warnings_json(codes: list[str]) -> list[dict]:
    table = {**WARNINGS, **REPORT_WARNINGS}
    return [{"code": c, "message": table.get(c, (c, False))[0], "blocking": table.get(c, ("", False))[1]}
            for c in codes]


def report_json(report: LabReport, *, detail: bool = False) -> dict:
    out = {
        "id": report.id, "status": report.status, "content_type": report.content_type,
        "size_bytes": report.size_bytes, "page_count": report.page_count,
        "created_at": report.created_at.isoformat(),
        "processed_at": report.processed_at.isoformat() if report.processed_at else None,
        "confirmed_at": report.confirmed_at.isoformat() if report.confirmed_at else None,
        "error_code": report.error_code,
        "error_message": FAILURE_MESSAGES.get(report.error_code) if report.error_code else None,
        "observation_count": len(report.observations) if report.status != "deleted" else 0,
    }
    if report.status == "deleted":
        out["deleted_at"] = report.deleted_at.isoformat() if report.deleted_at else None
        return out
    out["original_filename"] = report.original_filename
    meta = effective_metadata(report)
    out["sample_date"] = meta.get("sample_date")
    out["lab_name"] = meta.get("lab_name")
    if detail:
        out["metadata"] = {"extracted": report.metadata_raw, "corrections": report.metadata_user or {},
                           "effective": meta, "confirmed": report.metadata_confirmed}
        out["warnings"] = _warnings_json(report.warnings or [])
        out["blocking_warnings"] = blocking(report.warnings or [])
        out["stats"] = report.stats
        out["document"] = document_json(report.analysis)
        out["unread_lines"] = unread_state(report)
    return out


def document_json(analysis: dict | None) -> dict | None:
    """Phase 21: what the extraction found out about the document, for the review screen. Fingerprints (keyed
    hashes of names and report numbers) stay server-side."""
    if not analysis:
        return None
    pages_out = []
    for num, pg in sorted((analysis.get("pages") or {}).items(), key=lambda kv: int(kv[0])):
        q = pg.get("quality") or {}
        pages_out.append({"page": int(num), "route": pg.get("route"), "size": pg.get("size"),
                          "quality_issues": q.get("issues") or [], "quality_messages": q.get("messages") or [],
                          "retake_recommended": bool(q.get("retake_recommended")),
                          "preprocessing": [st.get("step") for st in (pg.get("preprocess") or {}).get("steps", [])
                                            if st.get("step") != "profile"]})
    pa = analysis.get("page_analysis") or {}
    return {"class": (analysis.get("document") or {}).get("class"),
            "coordinate_space": analysis.get("coordinate_space"), "pages": pages_out,
            "page_findings": [f for f in pa.get("findings") or [] if isinstance(f, str)],
            "quarantined_pages": pa.get("quarantined_pages") or [], "fasting": analysis.get("fasting"),
            "collection_time": analysis.get("collection_time"), "version": analysis.get("version")}


def same_file_uploads(s: Session, user_id: str) -> dict[str, dict]:
    """UX-03: this person's reports that hold the same file (keyed content hash). Nothing is deleted or merged; one copy
    is named as the one that counts: the first confirmed one, otherwise the first upload."""
    groups: dict[str, list] = {}
    q = select(LabReport.id, LabReport.content_hmac, LabReport.confirmed_at, LabReport.created_at, LabReport.status)
    for rid, digest, confirmed_at, created_at, status in s.execute(
            q.where(LabReport.user_id == user_id, LabReport.status != "deleted", LabReport.content_hmac.is_not(None))):
        order = (status != "confirmed", confirmed_at.isoformat() if confirmed_at else "", created_at.isoformat(), rid)
        groups.setdefault(digest, []).append(order)
    out = {}
    for members in groups.values():
        if len(members) > 1:
            first = min(members)
            for m in members:
                out[m[-1]] = {"copies": len(members), "counted_report_id": first[-1]}
    return out


# ------------------------------------------------------------------ upload
def create_report(s: Session, user_id: str, data: bytes, filename: str | None,
                  upload_key: str | None = None) -> tuple[LabReport, list[str]]:
    cfg = _cfg()
    store = file_store(cfg)
    require_consents(s, user_id)
    count = s.scalar(select(func.count()).select_from(LabReport).where(
        LabReport.user_id == user_id, LabReport.status != "deleted"))
    if count >= cfg["LAB_MAX_REPORTS_PER_USER"]:
        raise ApiError(409, "report_limit_reached", "You have reached the maximum number of stored reports.")
    try:
        info = inspect_upload(data, filename, cfg)
    except UploadRejected as exc:
        audit.record("lab.report.upload", "rejected", actor_user_id=user_id,
                     details={"error_code": exc.code, "size_bytes": len(data)})
        raise ApiError(exc.status, exc.code, exc.message) from exc
    digest = _content_hmac(data)
    notices = []
    if s.scalar(select(LabReport.id).where(LabReport.user_id == user_id, LabReport.content_hmac == digest,
                                           LabReport.status != "deleted").limit(1)):
        notices.append("duplicate_upload")
    try:
        key = store.put(data)
    except StorageUnavailable as exc:
        audit.record("lab.report.upload", "error", actor_user_id=user_id, details={"error_code": exc.code})
        raise ApiError(503, "storage_unavailable", "Your report could not be stored right now. Nothing was saved. "
                       "Please try again later.") from exc
    report = LabReport(user_id=user_id, status="uploaded", original_filename=(filename or "")[:255] or None,
                       content_type=info.content_type, file_kind="pdf" if info.kind == "pdf" else "image",
                       size_bytes=info.size_bytes, content_hmac=digest, storage_key=key, page_count=info.pages,
                       upload_key_hmac=_upload_key_hmac(user_id, upload_key) if upload_key else None)
    s.add(report)
    s.flush()
    s.add(LabExtractionJob(user_id=user_id, report_id=report.id, status="queued"))
    _audit(s, "lab.report.upload", actor_user_id=user_id, target_type="lab_report", target_id=report.id,
                 details={"content_type": info.content_type, "size_bytes": info.size_bytes, "pages": info.pages})
    return report, notices


# -------------------------------------------------------------- processing
def process_report(s: Session, report: LabReport, cfg: dict | None = None) -> LabReport:
    """Run extraction inline (LAB_PROCESS_MODE=inline, and the CLI). Failures are recorded, never raised to the
    user as stack traces. The asynchronous worker (labs/jobs.py) stores results with the same apply_extraction."""
    cfg = cfg or _cfg()
    if report.status not in ("uploaded", "processing"):
        return report
    if missing_consents(s, report.user_id):   # consent may have been withdrawn while queued
        return report
    if release.capability_problem(s, cfg, release.LABS):      # RB-3: also for the command line and any other caller
        return report
    job = s.scalar(select(LabExtractionJob).where(LabExtractionJob.report_id == report.id,
                                                  LabExtractionJob.status.in_(("queued", "running")))
                   .order_by(LabExtractionJob.created_at.desc()).limit(1))
    if job is None:
        job = LabExtractionJob(user_id=report.user_id, report_id=report.id)
        s.add(job)
    job.status, job.started_at, job.extractor_version = "running", utcnow(), EXTRACTOR_VERSION
    report.status = "processing"
    s.flush()
    kind = "pdf" if report.file_kind == "pdf" else "image"
    error_code, result = None, None
    try:
        data = file_store(cfg).get(report.storage_key or "")
        result = run_extraction(data, kind, cfg)
    except ExtractionFailed as exc:
        error_code = exc.code
    except Exception:  # noqa: BLE001 - never leak parser internals; record a generic failure
        log.exception("lab extraction failed for report %s", report.id)  # traceback has no report content
        error_code = "extraction_error"
    apply_extraction(s, report, job, result, error_code, cfg)
    return report


def apply_extraction(s: Session, report: LabReport, job: LabExtractionJob, result, error_code: str | None,
                     cfg: dict) -> None:
    """Store one extraction attempt's outcome on the report and its job (the only writer of extraction results)."""
    now = utcnow()
    report.processed_at, report.extractor_version = now, EXTRACTOR_VERSION
    job.finished_at, job.extractor_version = now, EXTRACTOR_VERSION
    job.lease_expires_at = None
    if error_code:
        report.status, report.error_code = "failed", error_code
        job.status, job.error_code = "failed", error_code
        _audit(s, "lab.report.process", "failure", actor_user_id=report.user_id, target_type="lab_report",
                     target_id=report.id, details={"error_code": error_code, "attempt": job.attempt})
        return
    report.metadata_raw = result.metadata.model_dump(mode="json", exclude_none=True)
    report.stats = result.stats
    report.analysis = getattr(result, "analysis", None)
    evidence = getattr(result, "evidence", None) or [None] * len(result.observations)
    report.page_count = result.stats.get("pages", report.page_count)
    for pos, (r, ev) in enumerate(zip(result.observations, evidence)):
        report.observations.append(LabObservation(
            user_id=report.user_id, position=pos, status="pending", raw=r.raw.model_dump(mode="json"),
            normalized=r.normalized.model_dump(mode="json"), warnings=list(r.warnings), confidence=r.confidence,
            source_page=r.raw.page, scorable=False, evidence=ev))
    report.warnings = list(result.report_warnings)
    if any(o.evidence for o in report.observations):
        # Phase 21: derive the stored warnings the same way every later refresh does, so that open uncertain
        # fields (needs_verification) block confirmation from the start
        refresh_report(report, cfg)
    report.status, report.error_code = "review_required", None
    job.status, job.stats = "succeeded", result.stats
    s.flush()
    _audit(s, "lab.report.process", actor_user_id=report.user_id, target_type="lab_report", target_id=report.id,
                 details={"pages": result.stats["pages"], "ocr_pages": result.stats["ocr_pages"],
                          "observations": len(result.observations), "attempt": job.attempt,
                          "warning_count": sum(len(r.warnings) for r in result.observations)})


def audit_event(s: Session, action: str, report: LabReport, details: dict) -> None:
    _audit(s, action, actor_user_id=report.user_id, target_type="lab_report", target_id=report.id, details=details)


def pending_reports(s: Session, limit: int = 50) -> list[LabReport]:
    return list(s.scalars(select(LabReport).where(LabReport.status.in_(("uploaded", "processing")))
                          .order_by(LabReport.created_at).limit(limit)))


# -------------------------------------------------------------- corrections
def _require_editable(report: LabReport) -> None:
    if report.status not in EDITABLE_STATES:
        raise ApiError(409, "invalid_state", f"A report in state '{report.status}' cannot be changed.",
                       report_status=report.status)


def _next_sequence(s: Session, report_id: str) -> int:
    return (s.scalar(select(func.max(LabRevision.sequence)).where(LabRevision.report_id == report_id)) or 0) + 1


def _lock_for_edit(s: Session, report: LabReport, *rows) -> None:
    """Serialise edits of one report: lock its row, then re-read it and the rows being changed.

    Without this, two requests for the same report (e.g. two quick "Matches report" clicks) could both read the
    same stored corrections and the later write would silently drop the earlier one, and both could take the same
    revision sequence (found while testing concurrent corrections on PostgreSQL in Phase 21). SQLite already
    serialises writers; FOR UPDATE is ignored there."""
    s.refresh(report, with_for_update=True)
    for row in rows:
        s.refresh(row)


def correct_observation(s: Session, report: LabReport, obs: LabObservation, data: dict) -> LabObservation:
    _lock_for_edit(s, report, obs)
    _require_editable(report)
    if obs.status == "rejected":
        raise ApiError(409, "invalid_state", "This result was excluded.")
    corr = ObservationCorrection.model_validate(data)
    fields = corr.model_fields_set - {"reason"}
    if not fields:
        raise ApiError(400, "no_changes", "Provide at least one field to correct.")
    if "test_id" in fields and corr.test_id is not None and corr.test_id not in get_catalogue().tests:
        raise ApiError(400, "unknown_test", "Unknown catalogue test id.", fields=["test_id"])
    before = dict(obs.user_values or {})
    after = dict(before)
    changes = {}
    for f in fields:
        new = getattr(corr, f)
        if f == "verified_fields":         # additive: a verification is never silently withdrawn
            old_v = sorted(before.get("verified_fields") or [])
            new_v = sorted(set(old_v) | set(new or []))
            if new_v != old_v:
                after[f] = new_v
                changes[f] = {"from": old_v, "to": new_v}
            continue
        if isinstance(new, str):
            new = new.strip() or None
        old = before.get(f, obs.raw.get(_RAW_FIELD.get(f, ""), None) if f != "test_id"
                         else (obs.normalized or {}).get("test_id"))
        if new == old:
            continue
        after[f] = new
        changes[f] = {"from": old, "to": new}
    if not changes:
        raise ApiError(400, "no_changes", "The submitted values are the same as the current ones.")
    if "printed_name" in after and not after["printed_name"]:
        raise ApiError(400, "invalid_field", "The test name cannot be empty.", fields=["printed_name"])
    obs.user_values = after
    s.add(LabRevision(user_id=report.user_id, report_id=report.id, observation_id=obs.id, kind="observation",
                      sequence=_next_sequence(s, report.id), changes=changes, reason=corr.reason))
    refresh_report(report, _cfg())
    _audit(s, "lab.observation.correct", actor_user_id=report.user_id, target_type="lab_observation",
                 target_id=obs.id, details={"fields": sorted(changes)})
    return obs


MAX_ADDED_RESULTS = 60


def add_observation(s: Session, report: LabReport, data: dict) -> LabObservation:
    """Store a result the person typed from the report because the reader missed it. Nothing is prefilled or guessed;
    the row goes through the same checks as an extracted one and is marked as typed for good."""
    _lock_for_edit(s, report)
    _require_editable(report)
    new = ObservationAddition.model_validate(data)
    typed = [o for o in report.observations if (o.raw or {}).get("source") == USER_ENTERED]
    if len(typed) >= MAX_ADDED_RESULTS:
        raise ApiError(409, "too_many_added_results", "No more results can be added to this report.")
    line = None
    if new.line_id:
        line = next((ln for ln in unread_state(report)["lines"] if ln["id"] == new.line_id), None)
        if line is None:
            raise ApiError(400, "unknown_line", "That line does not belong to this report.", fields=["line_id"])
    page = line["page"] if line else (new.page or 1)
    if page > (report.page_count or 1):
        raise ApiError(400, "invalid_field", "The report has no such page.", fields=["page"])
    raw = RawObservation(printed_name=new.printed_name, value_text=new.value, unit_text=new.unit or None,
                         reference_range_text=new.reference_range or None, page=page, source=USER_ENTERED,
                         source_text=line["text"] if line else "", line_confidence=1.0)
    res = normalize(raw, low_confidence=_cfg()["LAB_LOW_CONFIDENCE"])
    evidence = None
    if line and line.get("bbox"):       # where the person found it, so the source can still be shown next to it
        pg = ((report.analysis or {}).get("pages") or {}).get(str(page)) or {}
        evidence = {"page": page, "bbox": line["bbox"], "page_size": pg.get("size"),
                    "coordinate_space": (report.analysis or {}).get("coordinate_space"), "route": USER_ENTERED,
                    "association": USER_ENTERED, "uncertain_fields": [], "required_fields": [], "field_warnings": {}}
    obs = LabObservation(user_id=report.user_id, report_id=report.id, status="pending", raw=raw.model_dump(mode="json"),
                         position=max((o.position for o in report.observations), default=-1) + 1,
                         normalized=res.normalized.model_dump(mode="json"), warnings=list(res.warnings),
                         confidence=res.confidence, source_page=page, scorable=False, evidence=evidence)
    report.observations.append(obs)
    s.flush()
    if line:
        _settle_lines(report, [line["id"]], "added")
    s.add(LabRevision(user_id=report.user_id, report_id=report.id, observation_id=obs.id, kind="observation",
                      sequence=_next_sequence(s, report.id),
                      changes={"added": {"from": None, "to": {"printed_name": new.printed_name, "value": new.value,
                                                              "unit": new.unit or None,
                                                              "reference_range": new.reference_range or None}}}))
    refresh_report(report, _cfg())
    _audit(s, "lab.observation.add", actor_user_id=report.user_id, target_type="lab_observation", target_id=obs.id,
           details={"from_unread_line": bool(line)})
    return obs


def check_unread_lines(s: Session, report: LabReport, data: dict) -> LabReport:
    """The person compared unread lines with the report and says that they hold no result."""
    _lock_for_edit(s, report)
    _require_editable(report)
    req = UnreadLinesCheck.model_validate(data)
    state = unread_state(report)
    ids = [ln["id"] for ln in state["lines"] if ln["decision"] is None] if req.all else list(dict.fromkeys(req.line_ids))
    if not ids and not (req.all and state["not_shown"]):
        raise ApiError(400, "no_changes", "There is no line left to check.")
    new = _settle_lines(report, ids, "not_a_result", rest=req.all)
    s.add(LabRevision(user_id=report.user_id, report_id=report.id, kind="metadata",
                      sequence=_next_sequence(s, report.id),
                      changes={"unread_lines": {"from": None, "to": {"not_a_result": sorted(new)}}}))
    report.warnings = _report_warning_codes(report)
    _audit(s, "lab.report.unread_checked", actor_user_id=report.user_id, target_type="lab_report", target_id=report.id,
           details={"lines": len(new)})
    return report


def correct_metadata(s: Session, report: LabReport, data: dict) -> LabReport:
    _lock_for_edit(s, report)
    _require_editable(report)
    corr = MetadataCorrection.model_validate(data)
    fields = corr.model_fields_set
    if not fields:
        raise ApiError(400, "no_changes", "Provide sample_date or lab_name.")
    if "sample_date" in fields:
        if corr.sample_date is None:
            raise ApiError(400, "invalid_field", "The sample date cannot be cleared.", fields=["sample_date"])
        try:
            d = date.fromisoformat(corr.sample_date)
        except ValueError as exc:
            raise ApiError(400, "invalid_field", "Use the date format YYYY-MM-DD.", fields=["sample_date"]) from exc
        if d > date.today():
            raise ApiError(400, "invalid_field", "The sample date cannot be in the future.", fields=["sample_date"])
    current = effective_metadata(report)
    user = dict(report.metadata_user or {})
    changes = {}
    for f in fields:
        new = getattr(corr, f)
        new = new.strip() or None if isinstance(new, str) else new
        # Re-entering a date that was read as day/month/year confirms that reading.
        confirms_assumed = f == "sample_date" and bool(current.get("sample_date_assumed_day_first"))
        if new != current.get(f) or confirms_assumed:
            changes[f] = {"from": current.get(f), "to": new}
            user[f] = new
    if not changes:
        raise ApiError(400, "no_changes", "The submitted values are the same as the current ones.")
    report.metadata_user = user
    s.add(LabRevision(user_id=report.user_id, report_id=report.id, kind="metadata",
                      sequence=_next_sequence(s, report.id), changes=changes))
    report.warnings = _report_warning_codes(report)
    _audit(s, "lab.report.metadata_correct", actor_user_id=report.user_id, target_type="lab_report",
                 target_id=report.id, details={"fields": sorted(changes)})
    return report


def revisions(s: Session, report: LabReport) -> list[dict]:
    rows = s.scalars(select(LabRevision).where(LabRevision.report_id == report.id).order_by(LabRevision.sequence))
    return [{"sequence": r.sequence, "kind": r.kind, "observation_id": r.observation_id, "changes": r.changes,
             "reason": r.reason, "created_at": r.created_at.isoformat()} for r in rows]


# ------------------------------------------------------------- confirmation
def confirm_report(s: Session, report: LabReport, exclude: list[str]) -> LabReport:
    _lock_for_edit(s, report, *report.observations)   # a correction cannot slip in between check and confirm
    _require_editable(report)
    cfg = _cfg()
    ids = {o.id for o in report.observations}
    unknown = [i for i in exclude if i not in ids]
    if unknown:
        raise ApiError(400, "unknown_observation", "Some excluded ids do not belong to this report.")
    excluded = set(exclude)
    for o in report.observations:
        if o.id in excluded:
            o.status = "rejected"
    refresh_report(report, cfg)
    included = [o for o in report.observations if o.status != "rejected"]
    if not included:
        raise ApiError(409, "nothing_to_confirm", "At least one result must be included.")
    problems = {o.id: blocking(o.warnings or []) for o in included if blocking(o.warnings or [])}
    for o in included:           # UX-03: an unsure value cannot be confirmed unseen, mandatory check or not
        if unsure_fields(o) and "needs_verification" not in problems.get(o.id, []):
            problems[o.id] = [*problems.get(o.id, []), "needs_verification"]
    report_blocking = blocking(report.warnings or [])
    if problems or report_blocking:
        for o in report.observations:  # undo the exclusions: confirmation is all-or-nothing
            if o.id in excluded:
                o.status = "pending"
        raise ApiError(409, "unresolved_warnings", "Fix or exclude the flagged results before confirming.",
                       observations=problems, report=report_blocking)
    meta = effective_metadata(report)
    sample_date = date.fromisoformat(meta["sample_date"])
    now = utcnow()
    for o in included:
        res = _effective_result(o, cfg)
        n = res.normalized
        scorable = bool(n.test_id and n.canonical_value is not None and n.comparator is None)
        confirmed = ConfirmedObservation(
            test_id=n.test_id, test_name=n.test_name or (o.user_values or {}).get("printed_name")
            or o.raw["printed_name"], loinc=n.loinc, value=n.value, comparator=n.comparator, unit=n.unit,
            # The FULL printed range text is kept (Phase 12 fix, HAZ-035): storing only the parsed numeric
            # span dropped a unit or context wording ("2.0 - 3.0 mmol/L", "Desirable < 200") and so
            # defeated the interpretation engine's unit-mismatch and context-specific guards.
            reference_range_text=(res.raw.reference_range_text or n.reference_range.text).strip()
            if n.reference_range else None,
            printed_flag=n.printed_flag, canonical_value=n.canonical_value, canonical_unit=n.canonical_unit,
            sample_date=sample_date, scorable=scorable)
        o.confirmed = confirmed.model_dump(mode="json")
        o.status, o.scorable, o.confirmed_at = "confirmed", scorable, now
    report.metadata_confirmed = {k: meta.get(k) for k in ("lab_name", "sample_date")}
    report.status, report.confirmed_at = "confirmed", now
    _audit(s, "lab.report.confirm", actor_user_id=report.user_id, target_type="lab_report", target_id=report.id,
                 details={"confirmed": len(included), "excluded": len(excluded)})
    return report


def same_file_repeats(s: Session, user_id: str) -> set[str]:
    """Results that repeat the same file and count once. The data-quality package knows them and reads this package, so it
    registers its function here instead of being imported."""
    return _repeats[0](s, user_id)      # an error, not an empty answer, where nobody registered


_repeats: list[Callable[[Session, str], set[str]]] = []


def find_repeats_with(find: Callable[[Session, str], set[str]]) -> None:
    _repeats[:] = [find]


def confirmed_history(s: Session, user_id: str, test_id: str | None = None,
                      observation_id: str | None = None) -> list[dict]:
    """The only read path for later engines: user-confirmed observations, newest sample first.

    `printed_flag_text` is the flag exactly as printed on the report (for example "HH" or "CRIT"),
    kept so a laboratory's own critical marking is never lost; it is not used to classify anything.
    """
    q = (select(LabObservation, LabReport.id).join(LabReport, LabReport.id == LabObservation.report_id)
         .where(LabObservation.user_id == user_id, LabObservation.status == "confirmed",
                LabReport.status == "confirmed"))
    if observation_id:
        q = q.where(LabObservation.id == observation_id)
    out = []
    for obs, report_id in s.execute(q):
        c = obs.confirmed or {}
        if test_id and c.get("test_id") != test_id:
            continue
        out.append({"observation_id": obs.id, "report_id": report_id, **c,
                    "typed_by_user": (obs.raw or {}).get("source") == USER_ENTERED,
                    "printed_flag_text": (obs.raw or {}).get("flag_text"),
                    "confirmed_at": obs.confirmed_at.isoformat() if obs.confirmed_at else None})
    out.sort(key=lambda r: (r.get("sample_date") or "", r.get("test_id") or ""), reverse=True)
    return out


# ----------------------------------------------------------------- deletion
# Functions (session, report) called when a report is deleted, before its observations are removed,
# so later engines can remove results derived from it (PR 5: Vital Score snapshots).
_REPORT_DELETION_HOOKS: list = []


def on_report_deletion(fn):
    _REPORT_DELETION_HOOKS.append(fn)
    return fn


_RESULT_CHANGE_HOOKS: list = []


def on_result_change(fn):
    """Register fn(s, user_id, observation_ids) -> (kind, ids). It supersedes every current output of its own package
    that read one of these results. History rows are kept."""
    _RESULT_CHANGE_HOOKS.append(fn)
    return fn


def supersede_derived(s: Session, user_id: str, observation_ids: set[str]) -> dict[str, list[str]]:
    return {kind: sorted(ids) for kind, ids in (fn(s, user_id, set(observation_ids)) for fn in _RESULT_CHANGE_HOOKS)}


def supersede_current(s: Session, model, link, fk, user_id: str, observation_ids: set[str]) -> tuple[list[str], set[str]]:
    """Supersede the current rows of `model` whose recorded inputs (`link`) include one of the results. Returns their ids
    and the ids of every row that read them, current or not."""
    derived: set[str] = set(s.scalars(select(fk).where(link.user_id == user_id, link.observation_id.in_(list(observation_ids)))
                            .distinct()))
    rows: Any = s.scalars(select(model).where(model.user_id == user_id, model.id.in_(derived),
                                         model.status == "current")).all() if derived else []
    for r in rows:
        r.status = "superseded"
    return [r.id for r in rows], derived


def delete_report(s: Session, report: LabReport) -> None:
    """User deletion: remove file, observations, history and derived results; keep a content-free tombstone."""
    if report.status == "deleted":
        return
    from .jobs import cancel_for_report
    cancel_for_report(s, report.id, "report_deleted")    # a running worker discards its result (Phase 21B)
    for hook in _REPORT_DELETION_HOOKS:
        hook(s, report)
    keys = [report.storage_key]
    s.execute(delete(LabRevision).where(LabRevision.report_id == report.id))
    report.observations.clear()
    report.original_filename = report.metadata_raw = report.metadata_user = report.metadata_confirmed = None
    report.analysis = None
    report.storage_key = report.content_hmac = None
    report.warnings = report.stats = None
    report.status, report.deleted_at = "deleted", utcnow()
    ledger.record_after_commit(s, "report", [report.id])
    _delete_files_after_commit(s, keys, file_store())
    _audit(s, "lab.report.delete", actor_user_id=report.user_id, target_type="lab_report", target_id=report.id)


@ledger.after_restore("report")
def _delete_again(s: Session, numbers: list[str]) -> int:
    back = [r for r in ledger.present(s, LabReport.id, numbers) if r.status != "deleted"]
    for report in back:
        delete_report(s, report)
    return len(back)


def _erase_all(s: Session, user_id: str) -> dict:
    keys = list(s.scalars(select(LabReport.storage_key).where(LabReport.user_id == user_id,
                                                              LabReport.storage_key.is_not(None))))
    counts = {
        "lab_revisions": s.execute(delete(LabRevision).where(LabRevision.user_id == user_id)).rowcount,
        "lab_observations": s.execute(delete(LabObservation).where(LabObservation.user_id == user_id)).rowcount,
        "lab_extraction_jobs": s.execute(delete(LabExtractionJob).where(LabExtractionJob.user_id == user_id)).rowcount,
        "lab_reports": s.execute(delete(LabReport).where(LabReport.user_id == user_id)).rowcount,
    }
    try:
        store = file_store()
    except (ApiError, RuntimeError):
        store = None
    if store is not None:
        _delete_files_after_commit(s, keys, store)
    counts["lab_files"] = len(keys)
    return counts


# Withdrawing either consent erases all lab data (health_data_storage withdrawal also withdraws
# lab_report_processing, its dependent purpose, so this runs once in that case).
consent.on_withdraw("lab_report_processing")(_erase_all)
on_account_erasure(_erase_all)
