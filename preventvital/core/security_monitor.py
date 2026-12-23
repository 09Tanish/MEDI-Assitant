"""
Security monitoring (Phase 24): counts and alerts for operators. No identity, address, record or free text is returned.

Thresholds are operational starting points chosen by the developer, not measured norms [SPEC]. Alerts are returned to
the caller and logged by `maintenance` with a stable event name; this module sends nothing to anybody by itself.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select

from ..models import PUBLIC_REGISTRATION_ROLE, AuditEvent, DataDeletionRequest, Role, StaffSecondFactor, UserRole
from . import audit_seal
from .db import utcnow

WATCHED = {
    "failed_sign_ins": ("auth.login", "failure"),
    "failed_second_factor": ("auth.second_factor", "failure"),
    "second_factor_resets": ("admin.second_factor.reset", "success"),
    "account_mail_failures": ("account.mail", "failure"),
    "refused_other_persons_record": ("authz.cross_user_denied", "denied"),
    "refused_missing_role": ("authz.denied", "denied"),
    "rate_limited": ("security.rate_limited", "denied"),
    "role_grants": ("admin.role.grant", "success"),
    "accounts_erased": ("account.erased", "success"),
}
MAX_FAILED_PER_SOURCE = 30
MAX_CROSS_USER = 10
MAX_FAILED_SECOND_FACTOR = 10
MAX_MAIL_FAILURES = 3
MAX_QUEUE_AGE = timedelta(minutes=30)
MAINTENANCE_OVERDUE = timedelta(hours=26)


def _iso(t):
    return t.isoformat(timespec="seconds") if t else None


def status(s, ext, *, hours: int = 24, verify_audit: bool = True) -> dict:
    from ..labs.files import EncryptedFileStore
    from ..labs.models import LabExtractionJob, LabReport
    now = utcnow()
    since = now - timedelta(hours=hours)
    alerts: list[dict] = []

    def alert(severity, code, message):
        alerts.append({"severity": severity, "code": code, "message": message})

    def count(action, outcome):
        return s.scalar(select(func.count()).select_from(AuditEvent).where(
            AuditEvent.action == action, AuditEvent.outcome == outcome, AuditEvent.occurred_at >= since)) or 0

    counts = {name: count(*key) for name, key in WATCHED.items()}
    worst = s.scalar(select(func.count().label("n")).select_from(AuditEvent).where(
        AuditEvent.action == "auth.login", AuditEvent.outcome == "failure", AuditEvent.occurred_at >= since,
        AuditEvent.ip_hmac.is_not(None)).group_by(AuditEvent.ip_hmac).order_by(func.count().desc()).limit(1)) or 0
    if worst >= MAX_FAILED_PER_SOURCE:
        alert("warning", "sign_in_guessing", "One source failed to sign in many times.")
    if counts["failed_second_factor"] >= MAX_FAILED_SECOND_FACTOR:
        alert("error", "second_factor_guessing", "Many wrong second-step codes. Somebody may know the password of a staff account.")
    if counts["account_mail_failures"] >= MAX_MAIL_FAILURES:
        alert("error", "account_mail_failing", "The mail server refused account mail. Nobody can register or recover an account.")
    if counts["refused_other_persons_record"] >= MAX_CROSS_USER:
        alert("error", "record_probing", "Many requests asked for another person's record. All were refused.")

    set_up = select(StaffSecondFactor.user_id).where(StaffSecondFactor.confirmed_at.is_not(None))
    counts["staff_without_second_factor"] = s.scalar(
        select(func.count(func.distinct(UserRole.user_id))).join(Role, Role.id == UserRole.role_id)
        .where(Role.name != PUBLIC_REGISTRATION_ROLE, UserRole.user_id.not_in(set_up))) or 0

    oldest = s.scalar(select(func.min(LabExtractionJob.created_at)).where(LabExtractionJob.status == "queued"))
    queue = {"queued": s.scalar(select(func.count()).select_from(LabExtractionJob)
                                .where(LabExtractionJob.status == "queued")) or 0,
             "workers_lost": s.scalar(select(func.count()).select_from(LabExtractionJob).where(
                 LabExtractionJob.error_code == "worker_lost", LabExtractionJob.finished_at >= since)) or 0,
             "oldest_queued_minutes": int((now - oldest).total_seconds() // 60) if oldest else None}
    if oldest and now - oldest > MAX_QUEUE_AGE:
        alert("error", "reports_waiting", "Reports have waited too long to be read. Check that a worker is running.")
    if queue["workers_lost"] >= 3:
        alert("warning", "worker_crashes", "The report reader stopped unexpectedly several times.")

    overdue = s.scalar(select(func.count()).select_from(DataDeletionRequest).where(
        DataDeletionRequest.status == "scheduled", DataDeletionRequest.scheduled_for < now - timedelta(hours=24))) or 0
    if overdue:
        alert("error", "deletions_overdue", "Account deletions are overdue. Run maintenance.")
    last = s.scalar(select(func.max(AuditEvent.occurred_at)).where(AuditEvent.action == "ops.maintenance"))
    if last is None or now - last > MAINTENANCE_OVERDUE:
        alert("warning", "maintenance_overdue", "Maintenance has not run in the last day.")

    from ..knowledge import retraction_schedule
    if retraction_schedule.status()["overdue"]:
        alert("warning", "retraction_check_overdue", "Medical sources were not checked for retractions recently.")

    unlinked = None
    if ext.cfg.get("LAB_STORAGE_DIR"):
        known = set(s.scalars(select(LabReport.storage_key).where(LabReport.storage_key.is_not(None))))
        try:
            unlinked = len(set(EncryptedFileStore(ext.cfg["LAB_STORAGE_DIR"]).keys()) - known)
        except OSError:
            alert("error", "report_storage", "Report storage could not be read.")
    if unlinked:
        # Never deleted automatically: after a restore of an older database these may be valid, newer reports.
        alert("warning", "unlinked_files", "Encrypted report files exist that no record refers to. Review them.")

    seal = audit_seal.verify(s) if verify_audit else {"status": "not_checked"}
    if seal["status"] == "broken":
        alert("error", "audit_log_changed", "The audit log does not match its seals. Start the incident procedure.")
    return {"window_hours": hours, "generated_at": _iso(now), "counts": counts, "report_queue": queue,
            "deletions_overdue": overdue, "last_maintenance": _iso(last), "unlinked_report_files": unlinked,
            "audit_log": seal, "alerts": alerts}
