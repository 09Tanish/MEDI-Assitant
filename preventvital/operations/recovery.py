"""
Opening a restored database again (Phase 17, DR-02): `flask --app app preventvital recovery ...`

  status      the seven conditions, what is missing, and the lists that a person has to look at
  reconcile   delete and withdraw again, remove old sign-in data, end every session, stop the clinical functions
  remove-staff  take every staff right from an account that should not have it any more; the list then needs a new confirmation
  confirm     a named person has looked at one of the lists (`--code` proves which list it was)
  open        remove the lock; only when every condition holds, and by another person than the one who confirmed

Nothing here can be skipped by an option. Every condition is checked again at the moment of opening. Afterwards accounts and
own records work; reading of reports, answers and every other clinical function stay suspended until an administrator starts
them again in the usual way (assurance/suspension.py).

The names are typed in by whoever runs the command on the server. The program cannot check who somebody really is.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

import click
from flask import current_app
from flask.cli import AppGroup
from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from ..assurance import registry, suspension
from ..assurance.gates import release_problem
from ..assurance.models import ReviewerCredential, ServiceControl
from ..core import audit, audit_seal, recovery
from ..core.db import independent_session, utcnow
from ..core.environment import is_production
from ..core.models import PUBLIC_REGISTRATION_ROLE, AuthSession, PasswordResetToken, RecoveryLock, Role, StaffSecondFactor, User, UserRole
from ..labs.models import LabReport
from ..privacy import erasure, ledger
from . import maintenance
from .keys import own_targets

ACTOR = "recovery"
AGAIN = ("erased_again_after_restore", "conversations_deleted_again_after_restore", "consents_withdrawn_again_after_restore",
         "items_deleted_again_after_restore", "old_sign_in_data_removed_after_restore")
CONDITIONS = {
    "database": "The restore ended and every table and file is there",
    "deletions": "What was deleted since the backup is deleted again",
    "consents": "What was withdrawn since the backup is withdrawn again",
    "integrity": "Database, stored reports, keys and audit log are intact",
    "staff": "Staff accounts and their rights were looked at",
    "sessions": "Nobody is signed in, and no old reset or setup code works",
    "release": "Clinical functions are stopped and the release records were looked at",
}


class RecoveryError(RuntimeError):
    pass


def _ext():
    return current_app.extensions["preventvital"]


def _current(s: Session) -> RecoveryLock:
    lock = recovery.open_lock(s)
    if lock is None:
        raise RecoveryError("this database is not locked")
    return lock


def _code(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()[:12]


# ------------------------------------------------------------------------------------- the lists that a person looks at
def staff_list(s: Session) -> list[dict]:
    rows = s.execute(select(User, Role.name).join(UserRole, UserRole.user_id == User.id).join(Role, Role.id == UserRole.role_id)
                     .where(Role.name != PUBLIC_REGISTRATION_ROLE).order_by(User.email, Role.name)).all()
    return [{"account": u.email or u.id, "role": role, "status": u.status, "password": u.password_hash is not None,
             "authenticator": bool(s.scalar(select(StaffSecondFactor.confirmed_at).where(StaffSecondFactor.user_id == u.id)))}
            for u, role in rows]


def release_list(s: Session, cfg: dict) -> dict:
    """An approval that was withdrawn after the backup is valid again in it. Only a person can know that."""
    open_now = [c for c in sorted(registry.get().capabilities) if release_problem(s, cfg, c) is None] if is_production(cfg) else []
    reviewers = s.scalars(select(ReviewerCredential).where(ReviewerCredential.status == "verified")
                          .order_by(ReviewerCredential.verified_at))
    return {"environment": cfg["ENV_NAME"], "gates_apply": is_production(cfg), "capabilities_with_all_approvals": open_now,
            "verified_reviewers": [{"account": r.user_id, "qualification": r.qualification, "expires": r.expires_on}
                                   for r in reviewers]}


def ledger_list(lock: RecoveryLock) -> dict:
    """Nobody can see from a file that it is complete up to the loss: the time in between is for a person to judge."""
    d = lock.details
    return {"backup_made": d.get("backup_created_at"), "ledger_complete_until": (d.get("ledger") or {}).get("complete_until"),
            "entries": len(_entries())}


def database_list(s: Session) -> dict:
    """For a database that was put back without the tool: how old it is and what is in it."""
    return {"accounts": s.scalar(select(func.count()).select_from(User)),
            "reports": s.scalar(select(func.count()).select_from(LabReport)),
            "newest_sign_in": s.scalar(select(func.max(User.last_login_at)))}


def lists(s: Session, lock: RecoveryLock) -> dict:
    out = {"deletions": ledger_list(lock), "staff": staff_list(s), "release": release_list(s, _ext().cfg)}
    return out | ({"database": database_list(s)} if lock.source == "detected" else {})


def _entries() -> set[str]:
    target = ledger.path()
    return {x for x in target.read_text().splitlines() if x} if target is not None and target.exists() else set()


# ------------------------------------------------------------------------------------------------------- the conditions
def _confirmed(lock: RecoveryLock, item: str, shown) -> str | None:
    seen = lock.details.get("confirmed", {}).get(item)
    if seen is None:
        return "nobody has confirmed it"
    return None if seen["code"] == _code(shown) else "the list changed after it was confirmed"


def _again_problems(s: Session, consents: bool) -> list[str]:
    """Do it once more without keeping it: whatever is still found was not done."""
    done = ledger.reapply(s, ("consent", "pilot"))
    if not consents:
        done = erasure.reapply_ledger(s) + maintenance.STEP["conversations_deleted_again_after_restore"](s, _ext().cfg)
        done += ledger.reapply(s, [k for k in ledger.KINDS if k not in ("account", "chat", "vita", "consent", "pilot")])
    s.rollback()
    return [f"{done} item(s) are still there"] if done else []


def _ledger_problems(lock: RecoveryLock) -> list[str]:
    d, given = lock.details, lock.details.get("ledger")
    if ledger.path() is None:
        return ["no directory for the list of deletions is set"]
    if not given:
        return ["no list of deletions was given: restore or reconcile with --erasure-ledger"]
    if not given.get("complete_until"):
        return ["the list of deletions does not say until when it is complete, or lines are missing in it"]
    if d.get("backup_created_at") and datetime.fromisoformat(given["complete_until"]) < datetime.fromisoformat(d["backup_created_at"]):
        return ["the list of deletions is older than the backup"]
    return [] if len(_entries()) >= given["entries"] else ["entries of the list of deletions are missing on this server"]


def _integrity_problems(s: Session, app) -> list[str]:
    from ..ops import readiness
    out = [f"{name}: {c.get('code')}" for name, c in readiness(app)[1]["checks"].items()
           if name != "recovery" and c["status"] not in ("ok", "disabled")]
    if s.get_bind().dialect.name == "sqlite":
        if s.scalar(text("PRAGMA integrity_check")) != "ok" or s.execute(text("PRAGMA foreign_key_check")).first():
            out.append("the database file is damaged or rows refer to nothing")
    elif s.scalar(text("SELECT COUNT(*) FROM pg_constraint WHERE NOT convalidated")):
        out.append("a rule between tables was not checked")
    from ..core.filestore import open_store
    store = open_store(app.extensions["preventvital"].cfg, app.extensions["preventvital"].db)
    keys = [k for k in s.scalars(select(LabReport.storage_key)) if k]
    missing = len([k for k in keys if store is None or not store.exists(k)])
    if missing:
        out.append(f"{missing} stored report(s) are missing")
    for model, names in own_targets().items():
        for name in names:
            column = getattr(model, name)
            try:
                s.scalars(select(column).where(column.is_not(None)).limit(20)).all()        # reading decrypts
            except Exception:  # noqa: BLE001 - reported by table only
                out.append(f"{model.__tablename__}.{name} cannot be decrypted")
    if audit_seal.verify(s)["status"] == "broken":
        out.append("the audit log does not match its seals")
    return out


def _session_problems(s: Session) -> list[str]:
    live = s.scalar(select(func.count()).select_from(AuthSession).where(AuthSession.revoked_at.is_(None))) or 0
    resets = s.scalar(select(func.count()).select_from(PasswordResetToken).where(PasswordResetToken.used_at.is_(None))) or 0
    codes = s.scalar(select(func.count()).select_from(StaffSecondFactor).where(StaffSecondFactor.setup_code_hash.is_not(None))) or 0
    return [f"{live} session(s), {resets} reset link(s) and {codes} setup code(s) from the backup still work"] \
        if live or resets or codes else []


def conditions(s: Session, app) -> dict[str, list[str]]:
    """Condition -> what is missing. An empty list means that it holds now."""
    lock, cfg = _current(s), app.extensions["preventvital"].cfg
    shown, d = lists(s, lock), lock.details
    out: dict[str, list[str]] = {k: [] for k in CONDITIONS}
    if lock.source == "restore" and not d.get("restored"):
        out["database"].append("the restore did not end, or its check failed: restore again into a new database")
    for item in shown:
        if why := _confirmed(lock, item, shown[item]):
            out[item].append(why)
    if not d.get("reconciled_at"):
        for item in ("deletions", "consents", "sessions", "release"):
            out[item].append("`recovery reconcile` was not run")
    out["deletions"] += _ledger_problems(lock) + _again_problems(s, consents=False)
    out["consents"] += _again_problems(s, consents=True)
    out["integrity"] += _integrity_problems(s, app)
    out["sessions"] += _session_problems(s)
    if not all(suspension.stopped(s, cfg).values()):
        out["release"].append("the clinical functions are not stopped")
    s.rollback()
    return out


# ------------------------------------------------------------------------------------------------------------- the steps
def _change(**values) -> None:
    with independent_session() as s:
        lock = _current(s)
        lock.details = {**lock.details, **values}


def _take_ledger(given: dict | None) -> None:
    """The list that was given with the command, else the one that stayed on the volume for safekeeping."""
    beside = Path(_ext().cfg.get("LAB_STORAGE_DIR") or "/nowhere") / ledger.LEDGER_NAME       # where the restore put its list
    if beside.is_file() and beside != ledger.path():
        ledger.merge(x for x in beside.read_text().splitlines() if x)
    if given is not None:
        ledger.merge(given["ledger"])
        _change(ledger={"complete_until": given["complete_until"], "entries": len(set(given["ledger"]))})
        return
    with independent_session() as s:
        known = _current(s).details.get("ledger")
    target = ledger.path()
    until = ledger.complete_until(target) if target is not None else None
    if not known and until:
        _change(ledger={"complete_until": until.isoformat(), "entries": len(_entries())})


def _end_sign_ins(s: Session) -> None:
    now = utcnow()
    s.execute(update(AuthSession).where(AuthSession.revoked_at.is_(None)).values(revoked_at=now))
    s.execute(update(PasswordResetToken).where(PasswordResetToken.used_at.is_(None)).values(used_at=now))
    s.execute(update(StaffSecondFactor).values(setup_code_hash=None, setup_expires_at=None, pending_secret=None))


def reconcile(given: dict | None = None) -> dict:
    with independent_session() as s:
        _current(s)
    _take_ledger(given)
    done = maintenance.run()
    if done.get("skipped") or done["failed"]:
        raise RecoveryError("maintenance did not finish: " + (done.get("skipped") or ", ".join(done["failed"])))
    with independent_session() as s:
        _end_sign_ins(s)
        if not all(suspension.stopped(s, {}).values()):
            s.add(ServiceControl(action="suspended", actor_user_id=ACTOR,
                                 reason="Stopped by the recovery of a backup. Start it again after looking at the release records."))
    _change(reconciled_at=utcnow().isoformat(timespec="seconds"))
    counts = {k: done["counts"][k] for k in AGAIN}
    audit.record("ops.recovery.reconciled", details={"erased": counts})
    return counts


def _name(value: str) -> str:
    name = " ".join(value.split())
    if len(name) < 3 or len(name) > 120:
        raise RecoveryError("give the name of the person, 3 to 120 characters")
    return name


def confirm(item: str, by: str, code: str) -> None:
    name = _name(by)
    with independent_session() as s:
        lock = _current(s)
        shown = lists(s, lock)
        if item not in shown:
            raise RecoveryError(f"{item} needs no confirmation")
        if code != _code(shown[item]):
            raise RecoveryError("this code does not belong to the list as it is now; run `recovery status` again")
        done = {**lock.details.get("confirmed", {}), item: {"by": name, "code": code, "at": utcnow().isoformat(timespec="seconds")}}
        lock.details = {**lock.details, "confirmed": done}
    audit.record("ops.recovery.confirmed", details={"kind": item})


def remove_staff(account: str, by: str) -> int:
    """Staff cannot sign in while the database is locked, so a wrong right is taken away here. The person's own records stay."""
    name = _name(by)
    with independent_session() as s:
        lock = _current(s)
        user = s.scalar(select(User).where((func.lower(User.email) == account.strip().lower()) | (User.id == account.strip())))
        rights = s.execute(select(UserRole, Role.name).join(Role, Role.id == UserRole.role_id).where(
            UserRole.user_id == user.id, Role.name != PUBLIC_REGISTRATION_ROLE)).all() if user else []
        if not rights:
            raise RecoveryError("no account with staff rights has this address or number")
        for right, role in rights:
            s.delete(right)
            ledger.record_after_commit(s, "role", [ledger.at_this_moment(ledger.role_number(user.id, role), utcnow())])
        number, removed = user.id, sorted(role for _, role in rights)
        lock.details = {**lock.details, "staff_removed": [*lock.details.get("staff_removed", []), {"account": number, "by": name}]}
    for role in removed:
        audit.record("admin.role.revoke", target_type="user", target_id=number, details={"role": role})
    return len(removed)


def open_again(by: str) -> None:
    name = _name(by)
    with independent_session() as s:
        missing = {k: v for k, v in conditions(s, current_app).items() if v}
        if missing:
            raise RecoveryError("the service stays closed: " + "; ".join(f"{k}: {', '.join(v)}" for k, v in missing.items()))
        lock = _current(s)
        if name.casefold() in {c["by"].casefold() for c in lock.details["confirmed"].values()}:
            raise RecoveryError("somebody else than the person who confirmed the lists must open the service")
        audit_seal.set_aside(s, _ext().cfg, lock.seq)
        lock.released_at, lock.released_by, number = utcnow(), name, lock.seq
    audit.record("ops.recovery.opened", target_type="recovery_lock", target_id=str(number))


# --------------------------------------------------------------------------------------------------------- command line
group = AppGroup("recovery", help="Check a restored database and open it again.")


def _guard(fn, *args):
    try:
        return fn(*args)
    except RecoveryError as exc:
        raise click.ClickException(str(exc)) from exc


@group.command("status")
def status_cmd():
    with independent_session() as s:
        recovery.detect(s, _ext().cfg)
    with independent_session() as s:
        if recovery.open_lock(s) is None:
            click.echo("This database is not locked.")
            return
        shown = lists(s, _current(s))
        found = conditions(s, current_app)
    for i, (key, what) in enumerate(CONDITIONS.items(), 1):
        click.echo(f"{i}. [{'ok' if not found[key] else 'OPEN'}] {what}" + "".join(f"\n      - {x}" for x in found[key]))
    for item, value in shown.items():
        click.echo(f"\nTo look at: {item}   code: {_code(value)}\n{json.dumps(value, indent=2, default=str)}")
    raise SystemExit(1)         # locked


@group.command("reconcile")
@click.option("--erasure-ledger", type=click.Path(exists=True, dir_okay=False, path_type=Path),
              help="The current .erased-accounts file or the newest .pvledger copy, when the restore did not get it.")
def reconcile_cmd(erasure_ledger):
    given = None
    if erasure_ledger is not None:
        from ..privacy.ledger_copy import LedgerCopyError, read_ledger
        try:
            given = read_ledger(erasure_ledger)
        except LedgerCopyError as exc:
            raise click.ClickException(str(exc)) from exc
    for name, n in _guard(reconcile, given).items():
        click.echo(f"{name}: {n}")


@group.command("rebuild-list")
@click.option("--database-was-not-restored", is_flag=True, required=True, help="You have checked that this database was never put back.")
def rebuild_list_cmd(database_was_not_restored):
    """Write the lost file with the list of deletions again from the running database."""
    if not database_was_not_restored:
        raise click.ClickException("check first that the database was never put back")
    with independent_session() as s:
        recovery.detect(s, _ext().cfg)
    try:
        with independent_session() as s:
            if recovery.open_lock(s) is not None:
                raise click.ClickException("this database was restored: use `recovery reconcile` with the newest copy of the list")
            n = ledger.rebuild(s)
    except ledger.LedgerRebuildError as exc:
        raise click.ClickException(str(exc)) from exc
    audit.record("ops.ledger.rebuilt", details={"count": n})
    click.echo(f"List of deletions written again: {n} entries. Run maintenance and make a new encrypted copy.")


@group.command("confirm")
@click.argument("item", type=click.Choice(["deletions", "staff", "release", "database"]))
@click.option("--by", required=True, help="Name of the person who looked at the list.")
@click.option("--code", required=True, help="The code shown beside the list.")
def confirm_cmd(item, by, code):
    _guard(confirm, item, by, code)
    click.echo(f"Confirmed: {item}.")


@group.command("remove-staff")
@click.argument("account")
@click.option("--by", required=True, help="Name of the person who decided it.")
def remove_staff_cmd(account, by):
    click.echo(f"Rights removed: {_guard(remove_staff, account, by)}. Run `recovery status` for the new list.")


@group.command("open")
@click.option("--by", required=True, help="Name of the person who opens the service. Not one of those who confirmed.")
def open_cmd(by):
    _guard(open_again, by)
    click.echo("The service is open for accounts and own records. Clinical functions are still stopped: an administrator starts "
               "them under Staff Workspace.\nStaff without an authenticator app need `reset-second-factor`.")
