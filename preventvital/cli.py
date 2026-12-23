"""
Operator commands:  flask --app app preventvital <command>

  migrate             apply database migrations (stamps legacy MediBot databases first)
  revision            show the current migration revision
  create-admin        create the first administrator (password is prompted, never an argument); prints a setup code
  reset-second-factor end the sessions of a staff account, remove its authenticator app and print a new setup code
  process-deletions   execute account deletion requests whose grace period has ended
  purge-vita-conversations  delete VITA conversations past their retention date (schedule daily)
  rotate-encryption   re-encrypt health data and stored lab files with the first key in PREVENTVITAL_DATA_KEYS
  process-lab-reports run extraction for lab reports still waiting (when LAB_PROCESS_INLINE is off)
  lab-worker          Phase 21B asynchronous extraction worker (leases, retries, cancellation)
  maintenance         deletions, retention, erasures after a restore, audit seal, security alerts (schedule hourly)
  security-status     counts and alerts for operators; exit code 1 on an error-level alert
  generate-key        print a new random data encryption key
  enqueue-review-package  load knowledge/review/packages/<name>.json tasks into the assurance review queue
                      (idempotent; content changes retire the stale open version; approves nothing)
  knowledge ...       medical knowledge index: ingest, review, reindex, delete, health (see knowledge/cli.py)
  clinical ...        clinical rule configurations: import (as draft), list, readiness (see clinical/cli.py)
  score ...           Vital Score configurations: import (as draft), list, readiness, demo-activate (non-production)
  risk ...            Health risk rules: import (as draft), list, readiness, demo-activate (non-production)
  programs ...        Preventive programs and prioritization policies: import (as draft), list, readiness, demo-activate
"""
from __future__ import annotations

import logging

import click
from flask import current_app
from flask.cli import AppGroup
from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified

from . import migrate as migrations
from .accounts import second_factor
from .accounts import service as accounts
from .core import audit, crypto
from .core.authz import is_staff
from .core.db import independent_session, transaction, utcnow
from .core.errors import ApiError, clean_email
from .models import ROLE_ADMIN, Role, StaffSecondFactor, User, UserProfile

log = logging.getLogger(__name__)
group = AppGroup("preventvital", help="PreventVital operator commands.")


def _ext():
    return current_app.extensions["preventvital"]


@group.command("migrate")
def migrate_cmd():
    """Upgrade the database to the latest schema."""
    migrations.upgrade(_ext().cfg["DATABASE_URL"])
    click.echo(f"Database is at revision {migrations.current_revision(_ext().cfg['DATABASE_URL'])}.")


@group.command("revision")
def revision_cmd():
    click.echo(migrations.current_revision(_ext().cfg["DATABASE_URL"]) or "(no migrations applied)")


@group.command("create-admin")
@click.option("--email", required=True)
@click.password_option(prompt="Admin password", confirmation_prompt=True)
def create_admin(email, password):
    """Create an administrator account. Public registration can never do this."""
    try:
        email = clean_email(email)
    except ApiError as exc:
        raise click.BadParameter(exc.message) from exc
    errors = _ext().passwords.policy_errors(password, email)
    if errors:
        raise click.BadParameter(" ".join(errors))
    with independent_session() as s:
        if s.scalar(select(User.id).where(User.email == email)):
            raise click.ClickException("An account with this email already exists.")
        user = User(email=email, password_hash=_ext().passwords.hash(password), password_changed_at=utcnow())
        user.roles.append(s.scalar(select(Role).where(Role.name == ROLE_ADMIN)))
        s.add(user)
        s.flush()
        user_id = user.id
    with transaction():
        code = second_factor.issue_setup_code(user_id, None)
    audit.record("admin.bootstrap", actor_user_id=None, target_type="user", target_id=user_id,
                 details={"role": ROLE_ADMIN})
    click.echo(f"Administrator created (id {user_id}).")
    _show_setup_code(code)


def _show_setup_code(code: str) -> None:
    hours = _ext().cfg["SECOND_FACTOR_SETUP_TTL_SECONDS"] // 3600
    click.echo(f"Setup code for the authenticator app: {code}\nShown once, valid for {hours} hours. Hand it over in person; "
               "never send it to the mailbox of the account.")


@group.command("reset-second-factor")
@click.option("--email", required=True)
def reset_second_factor(email):
    """Recovery for a staff member who lost the authenticator app and the recovery codes. Check who is asking first."""
    with transaction() as s:
        user = s.scalar(select(User).where(User.email == email.strip().lower()))
        if user is None or not is_staff(user):
            raise click.ClickException("No staff account with this email.")
        code = accounts.restart_second_factor(user, None)
    audit.record("admin.second_factor.reset", target_type="user", target_id=user.id, details={"kind": "command_line"})
    accounts.notify(user, "second_factor_removed")
    _ext().tasks.wait()
    _show_setup_code(code)


@group.command("process-deletions")
def process_deletions():
    from .privacy import erasure
    completed = []
    with independent_session() as s:
        for req in erasure.due_requests(s):
            erasure.execute_deletion(s, req)
            completed.append((req.user_id, req.id, req.summary))
    for user_id, req_id, summary in completed:  # audit only after the erasure has committed
        audit.record("account.erased", actor_user_id=user_id, target_type="data_deletion_request",
                     target_id=req_id, details={"erased": summary})
    click.echo(f"Processed {len(completed)} deletion request(s).")


@group.command("enqueue-review-package")
@click.option("--name", default="evidence_governance", show_default=True)
@click.option("--admin-email", required=True, help="Administrator recorded as submitter (cannot review the items).")
@click.option("--check-stale", is_flag=True, help="Only report open items that no longer match the package.")
def enqueue_review_package(name, admin_email, check_stale):
    """Phase 18B: queue generated review-package tasks for credentialed reviewers."""
    import json
    from pathlib import Path

    from .assurance import workflow
    from .knowledge.corpus import KNOWLEDGE_ROOT
    path = KNOWLEDGE_ROOT / "review" / "packages" / f"{Path(name).name}.json"
    if not path.is_file():
        raise click.ClickException(f"No review package named {name}.")
    tasks = [t for t in json.loads(path.read_text()).get("sources", []) if "assurance_item_type" in t]
    if not tasks:
        raise click.ClickException("This package has no queueable tasks.")
    with independent_session() as s:
        admin = s.scalar(select(User).where(User.email == clean_email(admin_email)))
        if admin is None or ROLE_ADMIN not in admin.role_names:
            raise click.ClickException("An existing administrator account is required.")
        if check_stale:
            stale = workflow.stale_items(s, tasks)
            click.echo(json.dumps({"stale_open_items": len(stale), "items": stale[:50]}, indent=1))
            return
        result = workflow.enqueue_package_tasks(s, admin.id, tasks)
        admin_id = admin.id
    audit.record("assurance.review_package.enqueued", actor_user_id=admin_id, target_type="review_package",
                 target_id=name, details=result)
    click.echo(json.dumps(result))


@group.command("purge-vita-conversations")
def purge_vita_conversations():
    """Phase 10: enforce VITA_CONVERSATION_RETENTION_DAYS for every user, including users who never sign in again."""
    from .vita.conversations import purge_expired
    with independent_session() as s:
        n = purge_expired(s)
    audit.record("vita.conversations.purged", details={"count": n, "reason": "retention"})
    click.echo(f"Deleted {n} expired VITA conversation(s).")


def rotate_encryption() -> int:
    """Re-encrypt every encrypted column with the current primary key."""
    count = 0
    with independent_session() as s:
        for profile in s.scalars(select(UserProfile)):
            for attr in ("display_name", "health_data"):
                if getattr(profile, attr) is not None:
                    flag_modified(profile, attr)
            count += 1
    audit.record("security.key_rotation", details={"rotated": count})
    return count


_LAB_ENCRYPTED = {
    "LabReport": ("original_filename", "metadata_raw", "metadata_user", "metadata_confirmed", "analysis"),
    "LabObservation": ("raw", "normalized", "user_values", "confirmed", "evidence"),
    "LabRevision": ("changes", "reason"),
}


def rotation_targets() -> dict:
    """Every model and encrypted column that `rotate-encryption` re-encrypts. A test compares this with every
    EncryptedText/EncryptedJSON column in the schema, so a new encrypted column cannot be left on an old key."""
    from .assurance.models import ENCRYPTED_COLUMNS as ASSURANCE_ENCRYPTED  # Phase 9B: incident reports
    from .health.models import ENCRYPTED_COLUMNS as HEALTH_ENCRYPTED  # PR 9: vital signs, lifestyle, history, goals
    from .interpretation.models import LabInterpretation
    from .labs import models as lab_models
    from .programs.models import ProgramActivityRecord, ProgramEnrollment, ProgramEvaluation
    from .risk.models import RiskEvaluation
    from .score.models import VitalScoreSnapshot
    from .vita.models import ENCRYPTED_COLUMNS as VITA_ENCRYPTED  # Phase 10: conversations
    from .dataquality.models import ENCRYPTED_COLUMNS as DQ_ENCRYPTED  # Phase 20: amendments, review decisions
    from .experience.models import CareItem  # Phase 22: care notes
    targets = {UserProfile: ("display_name", "health_data"), StaffSecondFactor: ("secret", "pending_secret")}
    targets.update({getattr(lab_models, name): attrs for name, attrs in _LAB_ENCRYPTED.items()})
    targets.update({m: ("record",) for m in (LabInterpretation, VitalScoreSnapshot, RiskEvaluation, ProgramEvaluation,
                                             ProgramEnrollment, ProgramActivityRecord)})
    targets.update({**HEALTH_ENCRYPTED, **ASSURANCE_ENCRYPTED, **VITA_ENCRYPTED, **DQ_ENCRYPTED, CareItem: ("record",)})
    return targets


def rotate_lab_encryption() -> dict:
    """Re-encrypt lab report columns and stored files with the current primary key."""
    from .labs import models as lab_models
    from .labs.files import EncryptedFileStore
    counts = {"rows": 0, "files": 0}
    store_dir = _ext().cfg.get("LAB_STORAGE_DIR")
    store = EncryptedFileStore(store_dir) if store_dir else None
    with independent_session() as s:
        for name, attrs in _LAB_ENCRYPTED.items():
            for row in s.scalars(select(getattr(lab_models, name))):
                for attr in attrs:
                    if getattr(row, attr) is not None:
                        flag_modified(row, attr)
                counts["rows"] += 1
                if name == "LabReport" and row.storage_key and store is not None and store.exists(row.storage_key):
                    store.rotate(row.storage_key)
                    counts["files"] += 1
        for model, attrs in rotation_targets().items():
            if model.__name__ in _LAB_ENCRYPTED or model.__name__ == "UserProfile":
                continue  # lab tables done above (with their files); profiles by rotate_encryption()
            for row in s.scalars(select(model)):
                for attr in attrs:
                    if getattr(row, attr) is not None:
                        flag_modified(row, attr)
                counts["rows"] += 1
    audit.record("security.key_rotation", details={"rotated": counts["rows"] + counts["files"], "scope": "labs"})
    return counts


@group.command("rotate-encryption")
def rotate_encryption_cmd():
    click.echo(f"Re-encrypted {rotate_encryption()} profile(s) with the primary key.")
    labs = rotate_lab_encryption()
    click.echo(f"Re-encrypted {labs['rows']} lab record(s) and {labs['files']} lab file(s).")
    click.echo(f"Re-encrypted {current_app.extensions['medibot_store'].db.reseal_all()} saved anonymous chat(s).")


@group.command("maintenance")
def maintenance_cmd():
    """Phase 24: due deletions, retention, erasures after a restore, audit seal, and a security status check."""
    from .core import maintenance
    out = maintenance.run()
    click.echo("Maintenance: " + ", ".join(f"{k}={v}" for k, v in out["counts"].items()))
    for a in out["alerts"]:
        click.echo(f"ALERT {a['severity']} {a['code']}: {a['message']}")
    raise SystemExit(1 if out["failed"] else 0)


@group.command("security-status")
def security_status_cmd():
    """Counts and alerts only, never identities. Exit code 1 when an error-level alert is open."""
    import json

    from .core import security_monitor
    with independent_session() as s:
        out = security_monitor.status(s, _ext())
    click.echo(json.dumps(out, indent=1))
    raise SystemExit(1 if any(a["severity"] == "error" for a in out["alerts"]) else 0)


@group.command("process-lab-reports")
@click.option("--limit", default=50, show_default=True, help="Maximum reports to process.")
def process_lab_reports_cmd(limit):
    from .labs import service as labs
    done = 0
    with independent_session() as s:
        ids = [r.id for r in labs.pending_reports(s, limit)]
    for report_id in ids:
        with independent_session() as s:
            report = s.get(labs.LabReport, report_id)
            labs.process_report(s, report, _ext().cfg)
            done += 1
    click.echo(f"Processed {done} lab report(s).")


@group.command("lab-worker")
@click.option("--max-jobs", type=int, default=None, help="Stop after this many jobs (default: run until stopped).")
@click.option("--idle-exit", is_flag=True, help="Exit when the queue is empty (batch and test use).")
@click.option("--poll-seconds", type=float, default=2.0, show_default=True)
@click.option("--hard-deadline", is_flag=True,
              help="Let the system end this process when a document hangs. Run it under deploy/supervise.py.")
def lab_worker_cmd(max_jobs, idle_exit, poll_seconds, hard_deadline):
    """Phase 21B: run queued lab extractions, one at a time, until SIGTERM/SIGINT (deploy/entrypoint.sh worker)."""
    import signal

    from .labs import jobs
    cfg = _ext().cfg
    stop = {"flag": False}

    def _stop(*_):
        stop["flag"] = True          # finish the current document, then exit

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    if hard_deadline:
        cfg = dict(cfg, LAB_WORKER_HARD_KILL=True)
    if jobs.set_memory_limit(int(cfg.get("LAB_WORKER_MEMORY_MB") or 0)):
        click.echo(f"Worker address space limited to {cfg['LAB_WORKER_MEMORY_MB']} MB.")
    done = jobs.worker_loop(independent_session, cfg, max_jobs=max_jobs, idle_exit=idle_exit,
                            poll_seconds=poll_seconds, should_stop=lambda: stop["flag"])
    click.echo(f"Lab worker finished {done} job(s).")


@group.command("generate-key")
def generate_key_cmd():
    click.echo(crypto.generate_key())


from .knowledge.cli import knowledge_group  # noqa: E402

group.add_command(knowledge_group)

from .clinical.cli import clinical_group  # noqa: E402

group.add_command(clinical_group)

from .score.cli import score_group  # noqa: E402

group.add_command(score_group)

from .risk.cli import risk_group  # noqa: E402
from .programs.cli import programs_group  # noqa: E402

group.add_command(risk_group)
group.add_command(programs_group)

from .cardio.cli import cardio_group  # noqa: E402

group.add_command(cardio_group)
