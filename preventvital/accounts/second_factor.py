"""
Second factor for staff accounts (audit finding AUD-06-004): codes from an authenticator app.

* RFC 6238 time-based codes (RFC 4226, HMAC-SHA-1, 6 digits, 30 seconds), which every common authenticator app reads.
  One step of clock difference is accepted, and each code works once.
* Setting up needs three things: the password, a setup code that an administrator (or the operator at the command line)
  hands over in person, and a first code from the app. The setup code is never sent by e-mail, so somebody who reads
  the mailbox can reset the password but cannot set up a factor.
* Ten single-use recovery codes replace a lost app. Without app and recovery codes an administrator or the operator
  removes the factor; that ends every session of the account and starts the setup again.
* A password reset never removes or replaces the second factor.

Not phishing-resistant: a person can be tricked into typing a code into a false page. Passkeys (WebAuthn) are, and are
the recommended next step; they are bound to the final web address, which is not decided yet
(docs/security/ACCOUNT_SECURITY.md).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
from datetime import timedelta
from urllib.parse import quote, urlencode

from sqlalchemy import delete, func, select, update

from ..core.authz import hash_token, settings
from ..core.db import get_session, utcnow
from ..core.errors import ApiError
from ..core.models import StaffRecoveryCode, StaffSecondFactor, User
from ..privacy import ledger

STEP_SECONDS, DIGITS, DRIFT_STEPS = 30, 6, 1
RECOVERY_CODES = 10
ISSUER = "PreventVital"
_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"       # 32 signs without 0, 1, I and O: 5 bits each


def _new_code() -> str:
    """120 random bits in six groups of four, so that hashing without a salt is enough."""
    raw = "".join(secrets.choice(_ALPHABET) for _ in range(24))
    return "-".join(raw[i:i + 4] for i in range(0, 24, 4))


def _digest(code: str) -> str:
    return hash_token("".join(c for c in code.upper() if c.isalnum()))


def totp(secret: str, step: int) -> str:
    mac = hmac.new(base64.b32decode(secret), struct.pack(">Q", step), hashlib.sha1).digest()   # RFC 6238 default
    at = mac[-1] & 0x0F
    return str((struct.unpack(">I", mac[at:at + 4])[0] & 0x7FFFFFFF) % 10**DIGITS).zfill(DIGITS)


def _step_of(secret: str, code: str, after: int) -> int | None:
    """The time step this code belongs to, if it is valid now and newer than the last accepted one."""
    code = "".join(code.split())
    current, found = int(utcnow().timestamp()) // STEP_SECONDS, None
    for step in range(current - DRIFT_STEPS, current + DRIFT_STEPS + 1):
        if hmac.compare_digest(totp(secret, step).encode(), code.encode()) and step > after:
            found = step
    return found


def _lock(user_id: str) -> StaffSecondFactor | None:
    """The row, locked by a write, so that two requests cannot both use the same code (PostgreSQL and SQLite)."""
    s = get_session()
    s.execute(update(StaffSecondFactor).where(StaffSecondFactor.user_id == user_id).values(updated_at=utcnow()))
    return s.get(StaffSecondFactor, user_id, populate_existing=True)


def is_set_up(user_id: str) -> bool:
    return get_session().scalar(select(StaffSecondFactor.confirmed_at)
                                .where(StaffSecondFactor.user_id == user_id)) is not None


def recovery_codes_left(user_id: str) -> int:
    return get_session().scalar(select(func.count()).select_from(StaffRecoveryCode).where(
        StaffRecoveryCode.user_id == user_id, StaffRecoveryCode.used_at.is_(None))) or 0


def issue_setup_code(user_id: str, issued_by: str | None) -> str:
    """A new setup code; an older one stops working. Shown once to the person who hands it over."""
    s, code, now = get_session(), _new_code(), utcnow()
    row = _lock(user_id)
    if row is None:
        row = StaffSecondFactor(user_id=user_id, last_step=0, updated_at=now)
        s.add(row)
    row.setup_code_hash, row.setup_issued_by = _digest(code), issued_by
    row.setup_expires_at = now + timedelta(seconds=settings()["SECOND_FACTOR_SETUP_TTL_SECONDS"])
    row.pending_secret = None
    s.flush()
    return code


def remove(user_id: str) -> None:
    """Forget app and recovery codes. The caller ends the sessions and issues a new setup code."""
    s = get_session()
    s.execute(update(StaffSecondFactor).where(StaffSecondFactor.user_id == user_id).values(
        secret=None, pending_secret=None, confirmed_at=None, setup_code_hash=None, setup_expires_at=None,
        updated_at=utcnow()))
    s.execute(delete(StaffRecoveryCode).where(StaffRecoveryCode.user_id == user_id))
    ledger.record_after_commit(s, "factor", [ledger.at_this_moment(user_id, utcnow())])


def _setup_refused() -> ApiError:
    return ApiError(400, "invalid_setup_code", "This setup code is wrong, used or too old. Ask an administrator for a new one.")


def _may_set_up(row: StaffSecondFactor | None, setup_code: str | None) -> bool:
    """`setup_code` is None only for a replacement inside a session that has just given the present factor."""
    if row is None:
        return False
    if setup_code is None:
        return row.confirmed_at is not None
    return bool(row.confirmed_at is None and row.setup_code_hash and row.setup_expires_at and row.setup_expires_at > utcnow()
                and hmac.compare_digest(row.setup_code_hash, _digest(setup_code)))


def begin_setup(user: User, setup_code: str | None) -> dict:
    row = _lock(user.id)
    if not _may_set_up(row, setup_code):
        raise _setup_refused()
    row.pending_secret = base64.b32encode(secrets.token_bytes(20)).decode()
    label = quote(f"{ISSUER}:{user.email}")
    uri = f"otpauth://totp/{label}?" + urlencode({"secret": row.pending_secret, "issuer": ISSUER, "algorithm": "SHA1",
                                                  "digits": DIGITS, "period": STEP_SECONDS})
    return {"secret": row.pending_secret, "uri": uri, "qr_png": _qr_png(uri)}


def finish_setup(user: User, setup_code: str | None, code: str) -> list[str]:
    """Checks the first code of the new app, then replaces the factor. Returns new recovery codes, shown once."""
    row = _lock(user.id)
    if not _may_set_up(row, setup_code) or not row.pending_secret:
        raise _setup_refused()
    step = _step_of(row.pending_secret, code, 0)
    if step is None:
        raise ApiError(400, "invalid_code", "This code is not right. Check the time on your phone and enter the newest code.")
    now = utcnow()
    row.secret, row.pending_secret, row.last_step, row.confirmed_at = row.pending_secret, None, step, now
    row.setup_code_hash = row.setup_expires_at = None
    ledger.record_after_commit(get_session(), "factor", [ledger.at_this_moment(user.id, now)])
    return new_recovery_codes(user.id)


def new_recovery_codes(user_id: str) -> list[str]:
    s = get_session()
    s.execute(delete(StaffRecoveryCode).where(StaffRecoveryCode.user_id == user_id))
    codes = [_new_code() for _ in range(RECOVERY_CODES)]
    s.add_all([StaffRecoveryCode(user_id=user_id, code_hash=_digest(c)) for c in codes])
    return codes


def check_code(user_id: str, code: str) -> bool:
    row = _lock(user_id)
    if row is None or row.confirmed_at is None or not row.secret:
        return False
    step = _step_of(row.secret, code, row.last_step)
    if step is None:
        return False
    row.last_step = step
    return True


def use_recovery_code(user_id: str, code: str) -> bool:
    if not is_set_up(user_id):
        return False
    return get_session().execute(update(StaffRecoveryCode).where(
        StaffRecoveryCode.user_id == user_id, StaffRecoveryCode.code_hash == _digest(code),
        StaffRecoveryCode.used_at.is_(None)).values(used_at=utcnow())).rowcount == 1


def _qr_png(text: str) -> str | None:
    """The same address as a picture for the phone's camera, drawn on this server. None: the key can be typed instead."""
    try:
        import cv2
        dots = cv2.QRCodeEncoder.create().encode(text)
        dots = cv2.copyMakeBorder(dots, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255)
        dots = cv2.resize(dots, None, fx=5, fy=5, interpolation=cv2.INTER_NEAREST)
        ok, png = cv2.imencode(".png", dots)
        return "data:image/png;base64," + base64.b64encode(png.tobytes()).decode() if ok else None
    except Exception:  # noqa: BLE001 - never a reason to stop the setup
        return None
