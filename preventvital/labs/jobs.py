"""
Asynchronous laboratory extraction (Phase 21B, W22).

Jobs live in `lab_extraction_jobs` (one row per attempt) and are run by `flask preventvital lab-worker`, a separate
process. The web request only stores the encrypted original and queues a job. Nothing here changes what an
extraction produces: the worker calls the same `run_extraction` and stores its result with the same
`service.apply_extraction` as inline processing, so every review rule, warning and mandatory check is unchanged.

Job states:   queued -> running -> succeeded | failed | cancelled
              running (lease expired: the worker died) -> failed(worker_lost) + a new queued attempt, up to the limit

Guarantees, each covered by tests/labs/test_phase21b_jobs.py:
  * Bounded: at most LAB_QUEUE_MAX_PER_USER active jobs per user and LAB_QUEUE_MAX_TOTAL overall (HTTP 429 /
    503 before the file is stored); one document at a time per worker process; the existing per-document
    deadline, page, pixel and size limits apply; an optional address-space limit for the worker process.
  * Idempotent: a job is claimed by exactly one worker (row lock + status check); results are written only by
    the worker that still holds the lease, in one transaction that first locks the report row and re-checks
    report state, job state, cancellation and consent. A lost lease, a cancelled job, a deleted report, an erased
    account or withdrawn consent discards the result: nothing is written.
  * Safe retries: only failures that can be transient are retried (RETRYABLE); deterministic refusals such as
    `not_a_lab_report` or `image_too_blurry` are not. A failed attempt stores no observations, so a retry starts
    from the untouched original. Attempts are capped (LAB_MAX_ATTEMPTS).
  * Temporary files: the worker points `tempfile` at a private per-job directory (0700) inside LAB_WORK_DIR, removes
    it after every job and removes leftovers from crashed workers at start-up.
  * No report content in logs, audit details or job rows: ids, counts, attempt numbers and error codes only.
"""
from __future__ import annotations

import logging
import os
import shutil
import socket
import tempfile
import threading
import time
from datetime import timedelta
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.db import utcnow
from ..core.errors import ApiError
from . import service
from .models import LabExtractionJob, LabReport

log = logging.getLogger(__name__)

ACTIVE = ("queued", "running")
# Failures that a second attempt on the same untouched original can plausibly fix. Everything else is a
# property of the document (or of the deployment, e.g. ocr_unavailable) and is not retried automatically.
RETRYABLE = frozenset({"ocr_timeout", "processing_timeout", "extraction_error", "worker_lost", "cancelled"})
LEASE_MARGIN_SECONDS = 60


def worker_identity() -> str:
    return f"{socket.gethostname()[:40]}:{os.getpid()}"


def _lease_seconds(cfg: dict) -> int:
    return int(cfg.get("LAB_PROCESS_DEADLINE_SECONDS", 240)) + LEASE_MARGIN_SECONDS


def active_job(s: Session, report_id: str, lock: bool = False) -> LabExtractionJob | None:
    q = (select(LabExtractionJob).where(LabExtractionJob.report_id == report_id,
                                        LabExtractionJob.status.in_(ACTIVE))
         .order_by(LabExtractionJob.created_at.desc()).limit(1))
    return s.scalar(q.with_for_update() if lock else q)


def latest_job(s: Session, report_id: str) -> LabExtractionJob | None:
    return s.scalar(select(LabExtractionJob).where(LabExtractionJob.report_id == report_id)
                    .order_by(LabExtractionJob.attempt.desc(), LabExtractionJob.created_at.desc()).limit(1))


def attempts_used(s: Session, report_id: str) -> int:
    return int(s.scalar(select(func.count()).select_from(LabExtractionJob)
                        .where(LabExtractionJob.report_id == report_id)) or 0)


def check_capacity(s: Session, user_id: str, cfg: dict) -> None:
    """Refuse a new upload before anything is stored when the queue is full (bounded backlog)."""
    per_user = s.scalar(select(func.count()).select_from(LabExtractionJob)
                        .where(LabExtractionJob.user_id == user_id, LabExtractionJob.status.in_(ACTIVE))) or 0
    if per_user >= int(cfg["LAB_QUEUE_MAX_PER_USER"]):
        raise ApiError(429, "processing_queue_full",
                       "Your earlier reports are still being read. Try again when they have finished.")
    total = s.scalar(select(func.count()).select_from(LabExtractionJob)
                     .where(LabExtractionJob.status.in_(ACTIVE))) or 0
    if total >= int(cfg["LAB_QUEUE_MAX_TOTAL"]):
        raise ApiError(503, "processing_busy", "Report reading is busy right now. Try again in a few minutes.")


def enqueue(s: Session, report: LabReport, attempt: int = 1) -> LabExtractionJob:
    job = active_job(s, report.id)
    if job is not None:          # idempotent: never two active jobs for one report
        return job
    job = LabExtractionJob(user_id=report.user_id, report_id=report.id, status="queued", attempt=attempt)
    s.add(job)
    report.status, report.error_code = "uploaded", None
    s.flush()
    return job


# --------------------------------------------------------------------------- owner actions
def request_cancel(s: Session, report: LabReport) -> str:
    """Owner cancellation. Queued: cancelled at once. Running: flagged; the worker stops at its next checkpoint
    (or, if it has died, recovery cancels it) and discards anything it extracted. Returns the resulting state."""
    s.scalar(select(LabReport.id).where(LabReport.id == report.id).with_for_update())
    job = active_job(s, report.id, lock=True)
    if job is None or report.status not in ("uploaded", "processing"):
        raise ApiError(409, "not_processing", "This report is not being read.", report_status=report.status)
    now = utcnow()
    if job.status == "queued":
        job.status, job.error_code, job.finished_at = "cancelled", "cancelled", now
        report.status, report.error_code = "failed", "cancelled"
        state = "cancelled"
    else:
        job.cancel_requested_at = job.cancel_requested_at or now
        state = "cancelling"
    service.audit_event(s, "lab.report.cancel", report, {"attempt": job.attempt, "state": state})
    return state


def request_retry(s: Session, report: LabReport, cfg: dict) -> LabExtractionJob:
    s.scalar(select(LabReport.id).where(LabReport.id == report.id).with_for_update())
    if report.status != "failed":
        raise ApiError(409, "not_retryable", "Only a report that could not be read can be tried again.",
                       report_status=report.status)
    if report.error_code not in RETRYABLE:
        raise ApiError(409, "not_retryable", "Trying again would give the same result for this file. Upload a "
                       "clearer scan or the original PDF instead.", error_code=report.error_code)
    used = attempts_used(s, report.id)
    if used >= int(cfg["LAB_MAX_ATTEMPTS"]):
        raise ApiError(409, "attempts_exhausted", "This report has been tried the maximum number of times.")
    if not report.storage_key:
        raise ApiError(409, "not_retryable", "The original file is no longer stored.")
    check_capacity(s, report.user_id, cfg)
    job = enqueue(s, report, attempt=used + 1)
    service.audit_event(s, "lab.report.retry", report, {"attempt": job.attempt})
    return job


def cancel_for_report(s: Session, report_id: str, code: str) -> None:
    """Called when a report is deleted: any active job is cancelled; a running worker will discard its result."""
    now = utcnow()
    for job in s.scalars(select(LabExtractionJob).where(LabExtractionJob.report_id == report_id,
                                                        LabExtractionJob.status.in_(ACTIVE))):
        if job.status == "queued":
            job.status, job.error_code, job.finished_at = "cancelled", code, now
        else:
            job.cancel_requested_at = job.cancel_requested_at or now


# --------------------------------------------------------------------------- worker side
def recover_expired(s: Session, cfg: dict) -> int:
    """A running job whose lease expired belongs to a worker that died. Mark it failed(worker_lost) and queue
    another attempt if allowed; a cancellation that was pending becomes final. Returns jobs recovered."""
    now, n = utcnow(), 0
    for job in s.scalars(select(LabExtractionJob).where(LabExtractionJob.status == "running",
                                                        LabExtractionJob.lease_expires_at < now)
                         .with_for_update(skip_locked=True)):
        report = s.get(LabReport, job.report_id, with_for_update=True)
        n += 1
        job.finished_at = now
        if job.cancel_requested_at or report is None or report.status not in ("uploaded", "processing"):
            job.status, job.error_code = "cancelled", "cancelled"
            if report is not None and report.status == "processing":
                report.status, report.error_code = "failed", "cancelled"
            continue
        job.status, job.error_code = "failed", "worker_lost"
        if attempts_used(s, report.id) < int(cfg["LAB_MAX_ATTEMPTS"]):
            s.add(LabExtractionJob(user_id=report.user_id, report_id=report.id, status="queued",
                                   attempt=job.attempt + 1))
            report.status, report.error_code = "uploaded", None
        else:
            report.status, report.error_code = "failed", "worker_lost"
    s.flush()
    return n


def claim(s: Session, worker_id: str, cfg: dict) -> str | None:
    """Claim the oldest queued job. Exactly one worker can win a job: the row is locked (SKIP LOCKED on
    PostgreSQL, so workers do not wait on each other) and its status re-checked inside the lock."""
    job = s.scalar(select(LabExtractionJob).where(LabExtractionJob.status == "queued")
                   .order_by(LabExtractionJob.created_at).limit(1).with_for_update(skip_locked=True))
    if job is None:
        return None
    report = s.get(LabReport, job.report_id, with_for_update=True)
    now = utcnow()
    if report is None or report.status not in ("uploaded", "processing") or not report.storage_key:
        job.status, job.error_code, job.finished_at = "cancelled", "report_unavailable", now
        return None
    job.status, job.worker_id, job.started_at = "running", worker_id, now
    job.lease_expires_at = now + timedelta(seconds=_lease_seconds(cfg))
    report.status = "processing"
    s.flush()
    return job.id


def _still_wanted(s: Session, job_id: str, worker_id: str) -> bool:
    job = s.get(LabExtractionJob, job_id)
    return bool(job and job.status == "running" and job.worker_id == worker_id and not job.cancel_requested_at)


_TEMPDIR_LOCK = threading.Lock()


class _JobTempDir:
    """Point `tempfile` (and therefore pytesseract's image and output files) at a private directory for one job,
    and remove it afterwards whatever happens. `tempfile.tempdir` is process-global, so the switch is held under a
    process-wide lock: jobs in one process (several worker threads, as in tests) extract one at a time and the
    original value is always restored. A production worker runs one job at a time anyway. The inline (web) path
    never uses this."""

    def __init__(self, root: Path):
        self.root = root

    def __enter__(self) -> Path:
        _TEMPDIR_LOCK.acquire()
        try:
            self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
            self.path = Path(tempfile.mkdtemp(prefix="job-", dir=self.root))
            self._saved = tempfile.tempdir
            tempfile.tempdir = str(self.path)
        except BaseException:
            _TEMPDIR_LOCK.release()
            raise
        return self.path

    def __exit__(self, *exc) -> None:
        try:
            tempfile.tempdir = self._saved
            shutil.rmtree(self.path, ignore_errors=True)
        finally:
            _TEMPDIR_LOCK.release()


def clean_work_dir(root: Path) -> int:
    """Remove job directories left by a worker that was killed. Returns directories removed."""
    if not root.is_dir():
        return 0
    n = 0
    for child in root.iterdir():
        if child.name.startswith("job-"):
            shutil.rmtree(child, ignore_errors=True)
            n += 1
    return n


def work_dir(cfg: dict) -> Path:
    if cfg.get("LAB_WORK_DIR"):
        return Path(cfg["LAB_WORK_DIR"])
    return Path(cfg["LAB_STORAGE_DIR"]) / ".work"


def run_one(session_factory, worker_id: str, cfg: dict) -> str | None:
    """Claim and run one job. Returns the final job status, or None when the queue was empty.

    Three short transactions: claim; (no transaction) read the original and extract; commit-or-discard."""
    from .pipeline import run_extraction
    from .textract import ExtractionFailed

    with session_factory() as s:
        recover_expired(s, cfg)
        job_id = claim(s, worker_id, cfg)
        if job_id is None:
            return None
        job = s.get(LabExtractionJob, job_id)
        report = s.get(LabReport, job.report_id)
        report_id, storage_key, kind = report.id, report.storage_key, "pdf" if report.file_kind == "pdf" else "image"
        consent_missing = bool(service.missing_consents(s, report.user_id))

    result, error_code = None, None
    if consent_missing:
        error_code = "consent_missing"
    else:
        def stop() -> bool:
            with session_factory() as probe:
                return not _still_wanted(probe, job_id, worker_id)

        run_cfg = dict(cfg, LAB_STOP_CHECK=stop)
        _hard_deadline(cfg, on=True)
        try:
            with _JobTempDir(work_dir(cfg)):
                data = service.file_store(cfg).get(storage_key)
                result = run_extraction(data, kind, run_cfg)
                del data
        except ExtractionFailed as exc:
            error_code = exc.code
        except MemoryError:
            error_code = "extraction_error"
            log.warning("lab extraction ran out of memory for job %s", job_id)
        except Exception:  # noqa: BLE001 - never leak parser internals; the traceback has no report content
            log.exception("lab extraction failed for job %s", job_id)
            error_code = "extraction_error"
        finally:
            _hard_deadline(cfg, on=False)

    with session_factory() as s:
        report = s.get(LabReport, report_id, with_for_update=True)
        job = s.get(LabExtractionJob, job_id, with_for_update=True)
        now = utcnow()
        if job is None or report is None:          # account erased or consent withdrawn: rows are gone
            return "discarded"
        job.finished_at = now
        if job.status != "running" or job.worker_id != worker_id:
            return "discarded"                       # lease lost and recovered by another worker
        if job.cancel_requested_at or error_code == "cancelled" or report.status != "processing":
            job.status, job.error_code = "cancelled", "cancelled"
            if report.status == "processing":
                report.status, report.error_code = "failed", "cancelled"
            return "cancelled"
        if error_code is None and service.missing_consents(s, report.user_id):
            error_code = "consent_missing"
        if error_code == "consent_missing":
            job.status, job.error_code = "cancelled", "consent_missing"
            report.status, report.error_code = "uploaded", None   # nothing extracted; waits for consent or erasure
            return "cancelled"
        service.apply_extraction(s, report, job, result, error_code, cfg)
        return job.status


def _hard_deadline(cfg: dict, *, on: bool) -> None:
    """Phase 24: the deadline inside `run_extraction` is checked between steps, so a decoder stuck in native code would
    never reach it. In a supervised worker the kernel then ends the process (SIGALRM, default action). The supervisor
    starts a new one, and the job is recovered as worker_lost, with the usual limit on attempts."""
    if not cfg.get("LAB_WORKER_HARD_KILL"):
        return
    import signal
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.alarm(int(cfg.get("LAB_PROCESS_DEADLINE_SECONDS", 240)) + LEASE_MARGIN_SECONDS // 2 if on else 0)


def supervise(command: list[str], *, should_stop, max_restarts: int | None = None, backoff=(1, 2, 5, 15, 30)) -> int:
    """Run the worker as a child process and restart it when it dies (crash in a parser, memory limit, hard deadline).
    The child has its own process group, so an OCR program it left behind is ended too. Returns the restart count."""
    import signal
    import subprocess   # nosec B404 - fixed command built from sys.executable, never from input
    restarts = 0
    while not should_stop():
        started = time.monotonic()
        child = subprocess.Popen(command, start_new_session=True)   # nosec B603
        while child.poll() is None:
            if should_stop():
                child.terminate()       # finishes the current document
                try:
                    child.wait(timeout=25)
                except subprocess.TimeoutExpired:
                    pass
                break
            time.sleep(0.2)
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        code = child.wait()
        if should_stop() or code == 0:
            break
        restarts += 1
        log.error("lab worker ended unexpectedly (exit %s); restart %d", code, restarts)
        if max_restarts is not None and restarts >= max_restarts:
            break
        if time.monotonic() - started > 60:
            quick = 0
        else:
            quick = min(restarts, len(backoff)) - 1
        end = time.monotonic() + backoff[max(quick, 0)]
        while time.monotonic() < end and not should_stop():
            time.sleep(0.1)
    return restarts


def set_memory_limit(megabytes: int) -> bool:
    """Cap the worker's address space (Linux). 0 disables. A document that exceeds it fails with MemoryError,
    recorded as extraction_error, instead of taking the host down."""
    if not megabytes:
        return False
    try:
        import resource
    except ImportError:   # not available on this platform
        return False
    limit = int(megabytes) * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    return True


def worker_loop(session_factory, cfg: dict, *, max_jobs: int | None = None, idle_exit: bool = False,
                poll_seconds: float = 2.0, should_stop=lambda: False) -> int:
    """Process jobs until stopped. Returns the number of jobs finished."""
    worker_id = worker_identity()
    removed = clean_work_dir(work_dir(cfg))
    if removed:
        log.info("removed %d stale lab work directories", removed)
    done = 0
    while not should_stop() and (max_jobs is None or done < max_jobs):
        status = run_one(session_factory, worker_id, cfg)
        if status is None:
            if idle_exit:
                break
            time.sleep(poll_seconds)
            continue
        done += 1
    return done
