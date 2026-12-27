"""
Operator commands:  flask --app app preventvital <command>      (PreventVital on its own: --app preventvital_app)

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
  recovery ...        check a restored database and open it again (see operations/recovery.py)
  keys ...            state, rotation and recovery of the data keys (see operations/keys.py)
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
import os

import click
from flask import current_app
from flask.cli import AppGroup
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from . import migrate as migrations
from .accounts import second_factor
from .accounts import service as accounts
from .chatmemory.store import move_earlier_file
from .core import audit, crypto
from .core.authz import is_staff
from .core.db import independent_session, transaction, utcnow
from .core.errors import ApiError, clean_email
from . import data_access
from .operations.keys import group as keys_group
from .operations.recovery import group as recovery_group
from .operations.keys import rotate_encryption, rotate_lab_encryption, rotation_targets  # noqa: F401
from .core.models import ROLE_ADMIN, Role, User

log = logging.getLogger(__name__)
group = AppGroup("preventvital", help="PreventVital operator commands.")


def _ext():
    return current_app.extensions["preventvital"]


@group.command("migrate")
def migrate_cmd():
    """Upgrade the database to the latest schema."""
    migrations.upgrade(_ext().cfg["DATABASE_URL"])
    store = current_app.extensions.get("medibot_store")
    if store and (moved := move_earlier_file(store.db)):
        click.echo(f"Moved {moved} saved anonymous chat(s) from the earlier file into the database.")
    click.echo(f"Database is at revision {migrations.current_revision(_ext().cfg['DATABASE_URL'])}.")
    if role := os.environ.get(data_access.SETTING, "").strip():
        try:                                # MediBot's matter: PreventVital starts in any case, and MediBot stays closed
            _say_access(role, data_access.give(_ext().db.engine, role))
        except (data_access.DataAccessError, SQLAlchemyError) as exc:
            click.echo(f"MediBot's database role got no rights: {_reason(exc)}", err=True)


def _reason(exc: Exception) -> str:
    return str(exc) if isinstance(exc, data_access.DataAccessError) else type(exc).__name__


def _say_access(role: str, found: dict[str, list[str]]) -> bool:
    for x in found["more"]:
        click.echo(f"TOO MUCH: {x}", err=True)
    for x in found["less"]:
        click.echo(f"MISSING: {x}", err=True)
    right = not found["more"] and not found["less"]
    click.echo(f"MediBot's database role {role}: " + ("exactly the rights of governance/database_access.json" if right else "NOT as planned"))
    return right


@group.command("medibot-access")
@click.option("--role", envvar=data_access.SETTING, required=True, help="MediBot's role in this database (it must exist).")
@click.option("--check", is_flag=True, help="Change nothing, only compare.")
def medibot_access_cmd(role, check):
    """SEP-4: give MediBot's own database role exactly the rights it needs, and take away every other one."""
    engine = _ext().db.engine
    try:
        if check and engine.dialect.name != "postgresql":
            raise data_access.DataAccessError("only PostgreSQL has roles")
        found = data_access.differences(engine, role) if check else data_access.give(engine, role)
    except (data_access.DataAccessError, SQLAlchemyError) as exc:
        raise click.ClickException(_reason(exc)) from exc
    audit.record("security.database_access", "success" if not found["more"] and not found["less"] else "failure",
                 details={"kind": "check" if check else "give", "scope": "medibot"})
    raise SystemExit(0 if _say_access(role, found) else 1)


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


@group.command("rotate-encryption")
def rotate_encryption_cmd():
    click.echo(f"Re-encrypted {rotate_encryption()} profile(s) with the primary key.")
    labs = rotate_lab_encryption()
    click.echo(f"Re-encrypted {labs['rows']} lab record(s) and {labs['files']} lab file(s).")
    if store := current_app.extensions.get("medibot_store"):
        click.echo(f"Re-encrypted {store.db.reseal_all()} saved anonymous chat(s).")
    else:
        click.echo("Chats belong to MediBot: run flask --app medibot_app medibot rotate-encryption as well.")


@group.command("maintenance")
def maintenance_cmd():
    """Phase 24: due deletions, retention, erasures after a restore, audit seal, and a security status check."""
    from .operations import maintenance
    out = maintenance.run()
    click.echo("Maintenance: " + ", ".join(f"{k}={v}" for k, v in out["counts"].items()))
    for a in out["alerts"]:
        click.echo(f"ALERT {a['severity']} {a['code']}: {a['message']}")
    raise SystemExit(1 if out["failed"] else 0)


@group.command("security-status")
def security_status_cmd():
    """Counts and alerts only, never identities. Exit code 1 when an error-level alert is open."""
    import json

    from .operations import security_monitor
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


group.add_command(recovery_group)
group.add_command(keys_group)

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
