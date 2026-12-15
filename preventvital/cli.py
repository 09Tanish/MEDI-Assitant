"""
Operator commands:  flask --app app preventvital <command>

  migrate             apply database migrations (stamps legacy MediBot databases first)
  revision            show the current migration revision
  create-admin        create the first administrator (password is prompted, never an argument)
  process-deletions   execute account deletion requests whose grace period has ended
  rotate-encryption   re-encrypt health data with the first key in PREVENTVITAL_DATA_KEYS
  generate-key        print a new random data encryption key
"""
from __future__ import annotations

import click
from flask import current_app
from flask.cli import AppGroup
from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified

from . import migrate as migrations
from .core import audit, crypto
from .core.db import independent_session, utcnow
from .core.errors import ApiError, clean_email
from .models import ROLE_ADMIN, Role, User, UserProfile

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
    audit.record("admin.bootstrap", actor_user_id=None, target_type="user", target_id=user_id,
                 details={"role": ROLE_ADMIN})
    click.echo(f"Administrator created (id {user_id}).")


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


@group.command("rotate-encryption")
def rotate_encryption_cmd():
    click.echo(f"Re-encrypted {rotate_encryption()} profile(s) with the primary key.")


@group.command("generate-key")
def generate_key_cmd():
    click.echo(crypto.generate_key())
