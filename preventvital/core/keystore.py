"""
Data encryption keys that are never stored readable (audit finding AUD-06-010).

A key file (PREVENTVITAL_KEY_FILE) holds every data key wrapped, which means encrypted, by a second key that this server
does not store: the wrapping key. The file alone is useless, so it may lie on the data volume and in a backup.

    {"format": 1, "keys": [{"id": "k-…", "state": "active", "created_at": …, "wrapped": {"main": "…", "recovery": "…"}}]}

Who holds the wrapping key is one setting, PREVENTVITAL_KEY_WRAPPER:
* `file:/path`: a file that the platform mounts as a secret. Keeps keys out of environment variables, no more than that.
* `transit:https://host/v1/transit/keys/<name>`: the Transit interface of OpenBao or HashiCorp Vault. The wrapping key never
  leaves that service, and every start of the application is written to its log. The access token comes from the file
  PREVENTVITAL_KEY_WRAPPER_TOKEN_FILE. Tested against a local imitation only: no such service was available.
Another key management service needs one class with `wrap` and `unwrap`.

`recovery` is the same data key wrapped with a recovery key that exists only on paper or in a safe. It opens the data when
the wrapping key or its service is lost. States: `standby` (every instance can read with it, none writes), `active` (writes),
`retiring` (reads only), and `retired` (its material was removed; the entry stays as a record).
"""
from __future__ import annotations

import base64
import json
import os
import re
import secrets
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol
from urllib.parse import urlsplit

from cryptography.fernet import Fernet, InvalidToken

from .crypto import to_fernet_key
from .errors import ConfigError

FORMAT = 1
STATES = ("standby", "active", "retiring", "retired")
TIMEOUT = 10


class KeyStoreError(RuntimeError):
    """The message names a file, a key number or a service. It never contains key material."""


class Wrapper(Protocol):
    def wrap(self, key: str) -> str: ...

    def unwrap(self, wrapped: str) -> str: ...


class SecretWrapper:
    """The wrapping key is a secret of at least 32 characters."""

    def __init__(self, material: str) -> None:
        self._fernet = Fernet(to_fernet_key(material))

    def wrap(self, key: str) -> str:
        return self._fernet.encrypt(key.encode()).decode()

    def unwrap(self, wrapped: str) -> str:
        try:
            return self._fernet.decrypt(wrapped.encode()).decode()
        except InvalidToken as exc:
            raise KeyStoreError("the wrapping key does not open the key file") from exc


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None                 # the access token goes to the configured address and nowhere else


_open = urllib.request.build_opener(_NoRedirect).open


class TransitWrapper:
    """OpenBao or HashiCorp Vault, secrets engine `transit`."""

    def __init__(self, url: str, token: str) -> None:
        u = urlsplit(url)
        m = re.fullmatch(r"(/v1/[\w\-/]+)/keys/([\w\-]+)", u.path)
        local = u.hostname in ("127.0.0.1", "localhost", "::1")
        if not m or u.query or u.username or not (u.scheme == "https" or (u.scheme == "http" and local)):
            raise ConfigError("PREVENTVITAL_KEY_WRAPPER must look like transit:https://host/v1/transit/keys/name")
        self._base, self._name, self._token = f"{u.scheme}://{u.netloc}{m.group(1)}", m.group(2), token

    def _call(self, action: str, field: str, value: str) -> str:
        req = urllib.request.Request(f"{self._base}/{action}/{self._name}", method="POST",
                                     data=json.dumps({field: value}).encode(),
                                     headers={"X-Vault-Token": self._token, "Content-Type": "application/json"})
        try:
            with _open(req, timeout=TIMEOUT) as resp:
                data = json.loads(resp.read())["data"]
            return data["ciphertext" if action == "encrypt" else "plaintext"]
        except (urllib.error.URLError, OSError, ValueError, KeyError) as exc:
            raise KeyStoreError(f"the key service did not {action} a key ({type(exc).__name__})") from None

    def wrap(self, key: str) -> str:
        return self._call("encrypt", "plaintext", base64.b64encode(key.encode()).decode())

    def unwrap(self, wrapped: str) -> str:
        return base64.b64decode(self._call("decrypt", "ciphertext", wrapped)).decode()


def private_text(path: str | Path, what: str) -> str:
    """The content of a secret file. A file that other users of the computer can read is refused."""
    try:
        mode = os.stat(path).st_mode
        text = Path(path).read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError) as exc:
        raise ConfigError(f"{what} cannot be read") from exc
    if mode & 0o007:
        raise ConfigError(f"{what} can be read by every user of this computer: remove that permission")
    if not text:
        raise ConfigError(f"{what} is empty")
    return text


def secret(name: str) -> str | None:
    """A key that only a command needs (backups), from its variable or its file."""
    path = os.environ.get(name + "_FILE")
    return private_text(path, name + "_FILE") if path else os.environ.get(name)


def open_wrapper(setting: str, token_file: str | None = None) -> Wrapper:
    kind, _, where = setting.partition(":")
    if kind == "file" and where:
        material = private_text(where, "the file named in PREVENTVITAL_KEY_WRAPPER")
        if len(material) < 32:
            raise ConfigError("the wrapping key must be a random value of at least 32 characters")
        return SecretWrapper(material)
    if kind == "transit" and where:
        if not token_file:
            raise ConfigError("PREVENTVITAL_KEY_WRAPPER_TOKEN_FILE must name the file with the access token")
        return TransitWrapper(where, private_text(token_file, "PREVENTVITAL_KEY_WRAPPER_TOKEN_FILE"))
    raise ConfigError("PREVENTVITAL_KEY_WRAPPER must be file:<path> or transit:<url>")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class KeyFile:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    # ------------------------------------------------------------------ file
    def read(self) -> list[dict]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise KeyStoreError("the key file cannot be read") from exc
        keys = data.get("keys") if isinstance(data, dict) and data.get("format") == FORMAT else None
        if not keys or any(k.get("state") not in STATES for k in keys):
            raise KeyStoreError("the key file has an unknown format")
        if sum(k["state"] == "active" for k in keys) != 1:
            raise KeyStoreError("the key file must have exactly one active key")
        return keys

    def _write(self, keys: list[dict]) -> None:
        """The old file or the new one, never a half of either: losing this file can mean losing every record."""
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".keys-")
        try:
            with os.fdopen(fd, "w") as fh:
                json.dump({"format": FORMAT, "keys": keys}, fh, indent=1)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, self.path)
        except OSError:
            Path(tmp).unlink(missing_ok=True)
            raise

    @staticmethod
    def _entry(key: str, state: str, main: Wrapper, recovery: Wrapper) -> dict:
        return {"id": "k-" + secrets.token_hex(4), "state": state, "created_at": _now(),
                "wrapped": {"main": main.wrap(key), "recovery": recovery.wrap(key)}}

    # ------------------------------------------------------------------ use
    def create(self, main: Wrapper, recovery: Wrapper, existing: list[str] | None = None) -> None:
        """A new file. `existing`: the keys used so far, newest first, so that everything stored stays readable."""
        if self.path.exists():
            raise KeyStoreError("the key file exists already and is not overwritten")
        keys = list(existing or [Fernet.generate_key().decode()])
        self._write([self._entry(k, "active" if i == 0 else "retiring", main, recovery) for i, k in enumerate(keys)])

    def material(self, wrapper: Wrapper, copy: str = "main") -> list[str]:
        """Every usable data key, the active one first."""
        usable = [k for k in self.read() if k["state"] != "retired"]
        usable.sort(key=lambda k: k["state"] != "active")
        return [wrapper.unwrap(k["wrapped"][copy]) for k in usable]

    def describe(self) -> list[dict]:
        return [{k: e.get(k) for k in ("id", "state", "created_at", "changed_at")} for e in self.read()]

    def _find(self, keys: list[dict], key_id: str, state: str) -> dict:
        entry = next((k for k in keys if k["id"] == key_id), None)
        if entry is None or entry["state"] != state:
            raise KeyStoreError(f"{key_id} is not a key in state {state}")
        return entry

    # ------------------------------------------------------------------ rotation
    def add(self, main: Wrapper, recovery: Wrapper) -> str:
        keys = self.read()
        entry = self._entry(Fernet.generate_key().decode(), "standby", main, recovery)
        self._write([*keys, entry])
        return entry["id"]

    def promote(self, key_id: str) -> None:
        """Every instance must have been restarted since `add`: one that lacks the key could not read new records."""
        keys = self.read()
        new = self._find(keys, key_id, "standby")
        for k in keys:
            if k["state"] == "active":
                k.update(state="retiring", changed_at=_now())
        new.update(state="active", changed_at=_now())
        self._write(keys)

    def retire(self, key_id: str) -> None:
        """Removes the key for good. The caller has made sure that nothing is encrypted with it (cli: keys retire)."""
        keys = self.read()
        entry = self._find(keys, key_id, "retiring")
        entry.update(state="retired", changed_at=_now())
        entry.pop("wrapped")
        self._write(keys)

    def rewrap(self, opener: Wrapper, copy: str, main: Wrapper, recovery: Wrapper | None = None) -> int:
        """Wrap every key again: after a new wrapping key, or with the recovery key after the wrapping key was lost."""
        keys, n = self.read(), 0
        for k in keys:
            if k["state"] == "retired":
                continue
            key = opener.unwrap(k["wrapped"][copy])
            k["wrapped"]["main"] = main.wrap(key)
            if recovery is not None:
                k["wrapped"]["recovery"] = recovery.wrap(key)
            n += 1
        self._write(keys)
        return n
