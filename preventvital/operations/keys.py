"""
Key management for operators: `flask --app app preventvital keys …` (audit finding AUD-06-010).

  keys status             number, state and age of every data key, and how much is not yet encrypted with the active one
  keys create             write the key file from the keys in use; prints the recovery key once, to be kept offline
  keys add                add a new key that all instances can read and none writes with; then restart every instance
  keys promote ID         start writing with it; then restart every instance and run `rotate-encryption`
  keys retire ID          remove an old key; refused while anything is still encrypted with it
  keys rewrap             wrap all keys with a new wrapping key (PREVENTVITAL_KEY_WRAPPER_NEW)

After the wrapping key was lost the application cannot start. `python -m preventvital.operations.keys` opens the key file
with the recovery key and wraps every key again.

No command prints a data key. The recovery key is asked for on the terminal, never taken from an argument.
"""
from __future__ import annotations

import os
from typing import Any

import click
from cryptography.fernet import Fernet
from flask import current_app
from flask.cli import AppGroup
from sqlalchemy import LargeBinary, select, type_coerce
from sqlalchemy import Text as PlainText
from sqlalchemy.orm.attributes import flag_modified

from ..config import BASE_DIR, PREVENTVITAL
from ..core import audit
from ..core.crypto import EncryptionError, KeyRing, development_key, get_keyring
from ..core.db import independent_session
from ..core.errors import ConfigError
from ..core.filestore import DatabaseFileStore, open_store
from ..core.keystore import KeyFile, KeyStoreError, SecretWrapper, open_wrapper
from ..core.models import StaffSecondFactor, StoredFile, UserProfile

group = AppGroup("keys", help="Data encryption keys: state, rotation, recovery.")


def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


def _file() -> KeyFile:
    if not _cfg().get("KEY_FILE"):
        raise click.ClickException("PREVENTVITAL_KEY_FILE is not set. The keys come from PREVENTVITAL_DATA_KEYS.")
    return KeyFile(_cfg()["KEY_FILE"])


def _wrapper(name: str = "PREVENTVITAL_KEY_WRAPPER"):
    setting = os.environ.get(name) or ""
    if not setting:
        raise click.ClickException(f"{name} is not set.")
    return open_wrapper(setting, os.environ.get(name + "_TOKEN_FILE"))


def _recovery():
    return SecretWrapper(click.prompt("Recovery key", hide_input=True))


def _done(action: str) -> None:
    audit.record("security.key_management", details={"kind": action})


def not_with_active_key(columns: dict) -> int:
    """How many stored values and files the active key alone cannot open. Values are opened in memory, never shown."""
    ext = current_app.extensions["preventvital"]
    ring, n = get_keyring(), 0
    with ext.db.session_factory() as s:
        for model, attrs in columns.items():
            for attr in attrs:
                column = type_coerce(getattr(model, attr), PlainText)
                n += sum(not ring.is_current(v) for v in s.scalars(select(column).where(column.is_not(None))
                                                                   .execution_options(yield_per=500)))
        blobs = s.scalars(select(type_coerce(StoredFile.content, LargeBinary)).execution_options(yield_per=20))
        n += sum(not ring.is_current(bytes(b)) for b in blobs)
    store = open_store(ext.cfg, ext.db)
    if store is not None and not isinstance(store, DatabaseFileStore):
        n += sum(not ring.is_current(store.raw(k)) for k in store.keys())
    return n + _chats_on_an_older_key(ring)


def _chats_on_an_older_key(ring: KeyRing) -> int:
    if store := current_app.extensions.get("medibot_store"):
        return store.db.not_with_active_key()
    # PreventVital alone: chats have MediBot's key. Only those that need a key of PreventVital stand in the way of removing it.
    from ..chatmemory.models import ENCRYPTED_COLUMNS, SavedConversation, SavedMessage
    every: dict[Any, tuple[str, ...]] = {**ENCRYPTED_COLUMNS, SavedConversation: ("title",), SavedMessage: ("content", "refs")}
    with current_app.extensions["preventvital"].db.session_factory() as s:
        values = [v for model, names in every.items() for name in names
                  for v in s.scalars(select(type_coerce(getattr(model, name), PlainText)))]
    return sum(ring.opens(v) and not ring.is_current(v) for v in values if v)


# --------------------------------------------------------------------------- encrypt again with the active key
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


def rotation_targets() -> dict[Any, tuple[str, ...]]:
    """Every model and encrypted column that `rotate-encryption` re-encrypts. A test compares this with every
    EncryptedText/EncryptedJSON column in the schema, so a new encrypted column cannot be left on an old key."""
    from ..assurance.models import ENCRYPTED_COLUMNS as ASSURANCE_ENCRYPTED  # Phase 9B: incident reports
    from ..health.models import ENCRYPTED_COLUMNS as HEALTH_ENCRYPTED  # PR 9: vital signs, lifestyle, history, goals
    from ..interpretation.models import LabInterpretation
    from ..labs import models as lab_models
    from ..programs.models import ProgramActivityRecord, ProgramEnrollment, ProgramEvaluation
    from ..risk.models import RiskEvaluation
    from ..score.models import VitalScoreSnapshot
    from ..vita.models import ENCRYPTED_COLUMNS as VITA_ENCRYPTED  # Phase 10: conversations
    from ..dataquality.models import ENCRYPTED_COLUMNS as DQ_ENCRYPTED  # Phase 20: amendments, review decisions
    from ..experience.models import CareItem  # Phase 22: care notes
    from ..chatmemory.models import ENCRYPTED_COLUMNS as CHAT_ENCRYPTED
    targets: dict[Any, tuple[str, ...]] = {UserProfile: ("display_name", "health_data"), StaffSecondFactor: ("secret", "pending_secret")}
    targets.update({getattr(lab_models, name): attrs for name, attrs in _LAB_ENCRYPTED.items()})
    targets.update({m: ("record",) for m in (LabInterpretation, VitalScoreSnapshot, RiskEvaluation, ProgramEvaluation,
                                             ProgramEnrollment, ProgramActivityRecord)})
    for columns in (HEALTH_ENCRYPTED, ASSURANCE_ENCRYPTED, VITA_ENCRYPTED, DQ_ENCRYPTED, CHAT_ENCRYPTED):
        targets.update(columns)
    targets.update({CareItem: ("record",)})
    return targets


def own_targets() -> dict[Any, tuple[str, ...]]:
    """What this server may open: PreventVital on its own does not have the key of MediBot's chats."""
    from ..chatmemory.models import ENCRYPTED_COLUMNS as CHAT_ENCRYPTED
    alone = _cfg().get("APPLICATION") == PREVENTVITAL
    return {m: names for m, names in rotation_targets().items() if not (alone and m in CHAT_ENCRYPTED)}


def rotate_lab_encryption() -> dict:
    """Re-encrypt lab report columns and stored files with the current primary key."""
    from ..labs import models as lab_models
    from ..core.filestore import open_store
    counts = {"rows": 0, "files": 0}
    store = open_store(current_app.extensions["preventvital"].cfg, current_app.extensions["preventvital"].db)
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
    for model, attrs in own_targets().items():
        if model.__name__ in _LAB_ENCRYPTED or model.__name__ == "UserProfile":
            continue  # lab tables done above (with their files); profiles by rotate_encryption()
        with independent_session() as s:        # rows are locked, so that nothing written meanwhile is lost
            for row in s.scalars(select(model).with_for_update()):
                for attr in attrs:
                    if getattr(row, attr) is not None:
                        flag_modified(row, attr)
                counts["rows"] += 1
    audit.record("security.key_rotation", details={"rotated": counts["rows"] + counts["files"], "scope": "labs"})
    return counts


def _remaining() -> int:
    return not_with_active_key(own_targets())


@group.command("status")
def status_cmd():
    if _cfg().get("KEY_FILE"):
        for k in _file().describe():
            click.echo(f"{k['id']}  {k['state']:<9} created {k['created_at']}")
    else:
        click.echo("Keys come from an environment variable (PREVENTVITAL_DATA_KEYS). `keys create` moves them to a key file.")
    click.echo(f"Values and files not encrypted with the active key: {_remaining()}")


@group.command("create")
def create_cmd():
    path = _cfg().get("KEY_FILE") or os.environ.get("PREVENTVITAL_KEY_FILE_NEW")
    if not path:
        raise click.ClickException("Set PREVENTVITAL_KEY_FILE_NEW to the file to write.")
    recovery = Fernet.generate_key().decode()
    keys = _cfg()["DATA_KEYS"] or ([development_key(BASE_DIR)] if _cfg()["ENV_NAME"] == "development" else None)
    KeyFile(path).create(_wrapper(), SecretWrapper(recovery), keys)
    _done("create")
    click.echo("Key file written. Set PREVENTVITAL_KEY_FILE to it, remove PREVENTVITAL_DATA_KEYS and restart.")
    click.echo("Recovery key, shown only now. Keep it offline, with two people, away from this server:")
    click.echo(recovery)


@group.command("add")
def add_cmd():
    recovery = _recovery()
    _file().material(recovery, "recovery")          # a mistyped recovery key must not lock the new key's second copy
    key_id = _file().add(_wrapper(), recovery)
    _done("add")
    click.echo(f"{key_id} added in state standby. Restart every instance, then: keys promote {key_id}")


@group.command("promote")
@click.argument("key_id")
def promote_cmd(key_id):
    _file().promote(key_id)
    _done("promote")
    click.echo(f"{key_id} is active. Restart every instance, then run: flask --app app preventvital rotate-encryption")


@group.command("retire")
@click.argument("key_id")
def retire_cmd(key_id):
    active = KeyRing(_file().material(_wrapper())[:1])
    if not active.is_current(get_keyring().encrypt("check")):
        raise click.ClickException("This process still writes with an older key. Restart it first.")
    left = _remaining()
    if left:
        raise click.ClickException(f"{left} value(s) are not encrypted with the active key yet. Run rotate-encryption first.")
    _file().retire(key_id)
    _done("retire")
    click.echo(f"{key_id} removed. Backups made before the rotation need it: they can no longer be read without a copy.")


@group.command("rewrap")
def rewrap_cmd():
    n = _file().rewrap(_wrapper(), "main", _wrapper("PREVENTVITAL_KEY_WRAPPER_NEW"))
    _done("rewrap")
    click.echo(f"{n} key(s) wrapped again. Set PREVENTVITAL_KEY_WRAPPER to the new value and restart.")


def main() -> None:
    """Recovery without the application, which cannot start when its wrapping key is gone."""
    path = os.environ.get("PREVENTVITAL_KEY_FILE")
    if not path:
        raise SystemExit("PREVENTVITAL_KEY_FILE is not set.")
    try:
        n = KeyFile(path).rewrap(_recovery(), "recovery", _wrapper("PREVENTVITAL_KEY_WRAPPER_NEW"))
    except (KeyStoreError, ConfigError, EncryptionError, click.ClickException) as exc:
        raise SystemExit(f"Nothing was changed: {exc}") from None
    print(f"{n} key(s) recovered. Set PREVENTVITAL_KEY_WRAPPER to the new value and start the application.")


if __name__ == "__main__":
    main()
