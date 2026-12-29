"""
Security monitoring (Phase 24): counts and alerts for operators. No identity, address, record or free text is returned.

Thresholds are operational starting points chosen by the developer, not measured norms [SPEC]. Alerts are returned to
the caller and logged by `maintenance` with a stable event name; this module sends nothing to anybody by itself.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from ipaddress import ip_address
from pathlib import Path

from sqlalchemy import func, select, text

from ..core.models import PUBLIC_REGISTRATION_ROLE, AuditEvent, DataDeletionRequest, Role, StaffSecondFactor, UserRole
from ..assurance.models import IncidentReport
from ..core import audit_seal
from ..core.db import utcnow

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
WORKER_IDLE = timedelta(minutes=2)       # a waiting report is normally started within seconds
MAINTENANCE_OVERDUE = timedelta(hours=26)
MAX_BACKUP_AGE = timedelta(hours=26)
MAX_INCIDENT_AGE = timedelta(hours=1)
MAX_REHEARSAL_AGE = timedelta(days=35)
BACKUP_STATE = "backup-state.json"


def _iso(t):
    return t.isoformat(timespec="seconds") if t else None


def _recovery_alerts(s, cfg, now, alert) -> None:
    """Phase 17: a locked database, a lost list of deletions, backups that were not made or not tried."""
    from ..core import recovery
    from ..privacy import ledger
    if recovery.open_lock(s) is not None:
        alert("error", "recovery_open", "The database was restored and is locked until the recovery is finished.")
    if ledger.lost(s):
        alert("error", "ledger_missing", "The list of deletions is gone. A restore could bring deleted data back.")
    if cfg["ENV_NAME"] != "production":
        return
    done = backup_state(cfg)
    for name, code, limit, words in (
            ("backup", "backup_overdue", MAX_BACKUP_AGE, "No backup was made in the last day."),
            ("verified", "backup_not_verified", MAX_BACKUP_AGE, "No backup was read again and checked in the last day."),
            ("ledger_copy", "ledger_copy_overdue", MAX_BACKUP_AGE, "The list of deletions was not copied in the last day."),
            ("rehearsal", "restore_not_rehearsed", MAX_REHEARSAL_AGE, "No restore was tried in the last month.")):
        if name not in done or now - done[name] > limit:
            alert("error" if name in ("backup", "ledger_copy") else "warning", code, words)


def _database_address(s) -> str:
    """The address this program itself connected to; empty for a socket file."""
    return s.connection().connection.driver_connection.info.hostaddr or ""


def _plain_database_connection(s) -> bool:
    """PostgreSQL on another computer, reached without encryption (known limitation 180).

    A database in a container on this computer names the inner address of the container, so what the two ends say is not
    enough: a connection opened to this computer (127.0.0.0/8, ::1) is local. Where something here passes it on to another
    computer, this check does not see it."""
    if s.get_bind().dialect.name != "postgresql":
        return False
    here, there, encrypted = s.execute(text("SELECT host(inet_client_addr()), host(inet_server_addr()), "
                                            "(SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid())")).one()
    if there is None or here == there or encrypted:
        return False
    try:
        return not ip_address(_database_address(s)).is_loopback
    except ValueError:                          # unknown address: report it rather than stay silent
        return True


def backup_state(cfg) -> dict:
    """What tools/backup.py wrote down: name -> time of the last success."""
    directory = cfg.get("SAFEKEEPING_DIR") or cfg.get("LAB_STORAGE_DIR")
    try:
        raw = json.loads((Path(directory) / BACKUP_STATE).read_text())
        return {k: datetime.fromisoformat(v) for k, v in raw.items()}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def status(s, ext, *, hours: int = 24, verify_audit: bool = True) -> dict:
    from ..core.filestore import open_store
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
    if oldest and now - oldest > WORKER_IDLE and not s.scalar(select(func.count()).select_from(LabExtractionJob).where(
            LabExtractionJob.status == "running", LabExtractionJob.lease_expires_at > now)):
        alert("error", "worker_stopped", "A report is waiting and no worker is reading reports.")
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

    _recovery_alerts(s, ext.cfg, now, alert)
    waiting = s.scalar(select(func.min(IncidentReport.created_at)).where(IncidentReport.status == "new"))
    if waiting and now - waiting > MAX_INCIDENT_AGE:
        alert("error", "safety_incident_waiting", "A person reported a safety incident and nobody has looked at it.")
    from ..knowledge import retraction_schedule
    if retraction_schedule.status()["overdue"]:
        alert("warning", "retraction_check_overdue", "Medical sources were not checked for retractions recently.")

    unlinked = None
    store = open_store(ext.cfg, ext.db)
    if store is not None:
        known = set(s.scalars(select(LabReport.storage_key).where(LabReport.storage_key.is_not(None))))
        try:
            unlinked = len(set(store.keys()) - known)
        except OSError:
            alert("error", "report_storage", "Report storage could not be read.")
    if unlinked:
        # Never deleted automatically: after a restore of an older database these may be valid, newer reports.
        alert("warning", "unlinked_files", "Encrypted report files exist that no record refers to. Review them.")

    if not os.environ.get("PREVENTVITAL_KEY_FILE") and ext.cfg["ENV_NAME"] == "production":
        alert("warning", "keys_in_environment", "The data keys are readable in the settings of the server. "
                                                "Move them to a key file (docs/operations/KEY_MANAGEMENT.md).")
    if ext.cfg["ENV_NAME"] == "production" and _plain_database_connection(s):
        alert("error", "database_not_encrypted", "The connection to the database on another computer is not encrypted. "
                                                 "Add sslmode=verify-full to the address of the database.")
    seal = audit_seal.verify(s) if verify_audit else {"status": "not_checked"}
    copies = audit_seal.compare_copies(s, ext.cfg)
    if copies["status"] in ("changed", "missing"):
        alert("error", "audit_seals_differ", "The seals of the audit log differ from their copies outside the database. "
                                             "Start the incident procedure, unless an older backup was just restored.")
    elif copies["status"] == "unreadable":
        alert("error", "audit_seal_copies", "The copies of the audit seals cannot be read or written.")
    if seal["status"] == "broken":
        alert("error", "audit_log_changed", "The audit log does not match its seals. Start the incident procedure.")
    return {"window_hours": hours, "generated_at": _iso(now), "counts": counts, "report_queue": queue,
            "deletions_overdue": overdue, "last_maintenance": _iso(last), "unlinked_report_files": unlinked,
            "audit_log": seal, "audit_seal_copies": copies["status"], "alerts": alerts}
