"""
Invitation, eligibility, participation, withdrawal (docs/clinical/phase15/PILOT_PROTOCOL.md, section 4).

Two settings, checked when the server starts (config.py):
  PILOT_MODE          off (default) | synthetic. There is no value for real participants: that needs the approvals listed in
                      docs/clinical/phase15/ELIGIBILITY_MATRIX.md and a code change. Production refuses every value but off.
  PILOT_CAPABILITIES  the capabilities a pilot may use. Default: none.

In synthetic mode only addresses of the reserved test domains can be invited (RFC 2606, RFC 6761), so that no real person
can become a participant by mistake. A pilot setting never opens a release gate.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

from flask import current_app
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..accounts import service as accounts
from ..assurance.access import on_access
from ..core.authz import current_user
from ..core.db import utcnow
from ..core.errors import ApiError
from ..privacy import ledger
from ..privacy.erasure import on_account_erasure
from .models import PilotInvitation, PilotParticipant

INVITATION_DAYS = 14
CRITERIA_FILE = Path(__file__).resolve().parents[2] / "governance" / "pilot_eligibility.json"
TEST_DOMAINS = (".test", ".example", ".invalid", "@example.com", "@example.org", "@example.net")
HELP = "If you are in danger or feel very unwell, call 112. For a mental health crisis call Tele-MANAS 14416."


@lru_cache(maxsize=1)
def criteria() -> dict:
    return json.loads(CRITERIA_FILE.read_text(encoding="utf-8"))


def enabled(cfg: dict) -> bool:
    return cfg.get("PILOT_MODE", "off") != "off"


def _need(cfg: dict) -> None:
    if not enabled(cfg):
        raise ApiError(409, "pilot_off", "No pilot is running.")


def _digest(label: str, value: str) -> str:
    return hmac.new(current_app.config["SECRET_KEY"].encode(), f"pilot-{label}:{value}".encode(), hashlib.sha256).hexdigest()


# ------------------------------------------------------------------------------------------------ invitations
def invite(s: Session, cfg: dict, actor_id: str, email: str, screened) -> tuple[PilotInvitation, str]:
    """(invitation, code). The code is shown once. The clinical questions are asked by a trained person before this."""
    _need(cfg)
    if screened is not True:
        raise ApiError(400, "screening_required", "Confirm that trained study staff asked the clinical screening questions "
                                                  "in person and that the person can take part.", fields=["screened"])
    if not email.endswith(TEST_DOMAINS):
        raise ApiError(403, "synthetic_people_only", "Only invented people with a reserved test address can be invited.")
    if s.scalar(select(PilotInvitation.id).where(PilotInvitation.email_hash == _digest("email", email),
                                                 PilotInvitation.revoked_at.is_(None), PilotInvitation.used_at.is_(None),
                                                 PilotInvitation.expires_at > utcnow())):
        raise ApiError(409, "already_invited", "This address already has an open invitation.")
    code = secrets.token_urlsafe(24)
    row = PilotInvitation(code_hash=_digest("code", code), email_hash=_digest("email", email), created_by=actor_id,
                          study_number=f"PV-{secrets.token_hex(5).upper()}", expires_at=utcnow() + timedelta(days=INVITATION_DAYS))
    s.add(row)
    s.flush()
    return row, code


def revoke_invitation(s: Session, invitation_id: str) -> PilotInvitation:
    row = s.get(PilotInvitation, invitation_id)
    if row is None:
        raise ApiError(404, "not_found", "Not found.")
    if row.used_at is not None:
        raise ApiError(409, "already_used", "This invitation was used. Exclude the participant instead.")
    row.revoked_at = row.revoked_at or utcnow()
    return row


def _open(email: str):
    return (PilotInvitation.email_hash == _digest("email", email), PilotInvitation.used_at.is_(None),
            PilotInvitation.revoked_at.is_(None), PilotInvitation.expires_at > utcnow())


def check_code(s: Session, cfg: dict, email: str, code) -> None:
    """Registration while a pilot runs: only with an open invitation for this address."""
    if not enabled(cfg):
        return
    ok = isinstance(code, str) and 0 < len(code) <= 100 and s.scalar(
        select(PilotInvitation.id).where(PilotInvitation.code_hash == _digest("code", code), *_open(email)))
    if not ok:
        raise ApiError(403, "invitation_required", "Accounts are open to invited people only. Check the invitation code and "
                                                   "use the address that was invited.")


def claim(s: Session, cfg: dict, email: str, user_id: str) -> None:
    """The account is made: the invitation is used up. One statement, so that two requests cannot both win."""
    if not enabled(cfg):
        return
    done: Any = s.execute(update(PilotInvitation).where(*_open(email)).values(used_at=utcnow(), used_by=user_id)
                     .execution_options(synchronize_session=False))
    if done.rowcount != 1:
        raise ApiError(403, "invitation_required", "The invitation is no longer valid.")


accounts.on_registration(check_code, claim)


# ------------------------------------------------------------------------------------------------ participation
def participant(s: Session, user_id: str) -> PilotParticipant | None:
    return s.scalar(select(PilotParticipant).where(PilotParticipant.user_id == user_id))


def enrol(s: Session, cfg: dict, user_id: str, data: dict) -> PilotParticipant:
    """Every answer has to be right; nothing about a wrong or missing answer is stored."""
    _need(cfg)
    if participant(s, user_id) is not None:
        raise ApiError(409, "already_decided", "You are already in the pilot, or you left it.")
    inv = s.scalar(select(PilotInvitation).where(PilotInvitation.used_by == user_id, PilotInvitation.revoked_at.is_(None)))
    if inv is None:
        raise ApiError(403, "invitation_required", "Only invited people can take part.")
    c, answers = criteria(), data.get("answers")
    if data.get("consent") is not True or data.get("consent_version") != c["consent_version"]:
        raise ApiError(400, "consent_required", "Taking part needs your consent to the current study information.",
                       fields=["consent", "consent_version"])
    wanted = {q["id"]: q["required_answer"] for q in c["self_declared"]}
    if not isinstance(answers, dict) or set(answers) != set(wanted) or not all(isinstance(v, bool) for v in answers.values()):
        raise ApiError(400, "invalid_field", "Answer every question with yes or no.", fields=["answers"])
    age = data.get("age")
    if not isinstance(age, int) or isinstance(age, bool):
        raise ApiError(400, "invalid_field", "Enter your age in years.", fields=["age"])
    if not c["age"]["min"] <= age <= c["age"]["max"] or answers != wanted:
        raise ApiError(403, "not_eligible", "You cannot take part in this pilot. That says nothing about your health. Your "
                                            "account and your data stay as they are. " + HELP)
    row = PilotParticipant(study_number=inv.study_number, user_id=user_id, status="enrolled", criteria_version=c["version"],
                           consent_version=c["consent_version"])
    s.add(row)
    try:
        s.flush()
    except IntegrityError as exc:
        s.rollback()
        raise ApiError(409, "already_decided", "You are already in the pilot, or you left it.") from exc
    return row


def end(s: Session, row: PilotParticipant | None, status: str, by: str) -> PilotParticipant:
    """Withdrawal always works, whatever the pilot mode is, without a reason and at once."""
    if row is None:
        raise ApiError(404, "not_found", "There is no participation to end.")
    if row.status == "enrolled":
        row.status, row.ended_at, row.ended_by = status, utcnow(), by
        if status == "withdrawn" and row.user_id:
            ledger.record_after_commit(s, "pilot", [row.user_id])       # one participation per account, for ever
    return row


@ledger.after_restore("pilot")
def _end_again(s: Session, numbers: list[str]) -> int:
    back = [r for r in ledger.present(s, PilotParticipant.user_id, numbers) if r.status == "enrolled"]
    for row in back:
        end(s, row, "withdrawn", "participant")
    return len(back)


@on_access
def capability_problem(s: Session, cfg: dict, capability: str, participant_needed: bool) -> str | None:
    """While a pilot runs: only its capabilities, and only for its participants. This can close something, never open it."""
    if not enabled(cfg):
        return None
    if capability not in cfg.get("PILOT_CAPABILITIES", ()):
        return "not_in_pilot"
    if not participant_needed:
        return None
    user = current_user()
    row = participant(s, user.id) if user is not None else None
    return None if row is not None and row.status == "enrolled" else "pilot_participants_only"


def overview(s: Session, cfg: dict) -> dict:
    n = lambda *where: s.scalar(select(func.count()).select_from(PilotInvitation).where(*where)) or 0  # noqa: E731
    by = {st: s.scalar(select(func.count()).select_from(PilotParticipant).where(PilotParticipant.status == st)) or 0
          for st in ("enrolled", "withdrawn", "excluded")}
    return {"mode": cfg.get("PILOT_MODE", "off"), "real_participants_possible": False,
            "capabilities": sorted(cfg.get("PILOT_CAPABILITIES", ())), "participants": by,
            "invitations": {"open": n(PilotInvitation.used_at.is_(None), PilotInvitation.revoked_at.is_(None),
                                      PilotInvitation.expires_at > utcnow()), "used": n(PilotInvitation.used_at.is_not(None)),
                            "revoked": n(PilotInvitation.revoked_at.is_not(None))}}


@on_account_erasure
def _erase(s: Session, user_id: str) -> dict:
    """The study number stays for the safety count; nothing leads from it to the person any more."""
    row = participant(s, user_id)
    if row is not None:
        end(s, row, "withdrawn", "erasure")
        row.user_id = None
    for inv in s.scalars(select(PilotInvitation).where(PilotInvitation.used_by == user_id)):
        inv.used_by, inv.email_hash = None, "erased"
    return {"pilot_participation": int(row is not None)}
