"""CG-03: the controls of an invited pilot. Nobody here is real, and no setting makes a pilot with real people possible."""
from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path
from threading import Barrier, Thread

import pytest
from sqlalchemy import select, update

from preventvital.assurance import access
from preventvital.config import ConfigError, load_config
from preventvital.core.db import utcnow
from preventvital.models import AuditEvent, User
from preventvital.pilot.models import PilotInvitation, PilotParticipant
from tests.dataquality.test_postgres import pg_app  # noqa: F401
from tests.foundation.conftest import PASSWORD, Api, make_app  # noqa: F401
from tests.health.conftest import bp
from tests.interpretation.conftest import staff
from tests.production import set_env

P, AP = "/api/v1/pilot", "/api/v1/admin/pilot"
CRITERIA = json.loads(Path("governance/pilot_eligibility.json").read_text(encoding="utf-8"))
RIGHT = {q["id"]: q["required_answer"] for q in CRITERIA["self_declared"]}
BODY = {"answers": RIGHT, "age": 40, "consent": True, "consent_version": CRITERIA["consent_version"]}
ON = {"PILOT_MODE": "synthetic", "PILOT_CAPABILITIES": (access.TRACKING, access.ANSWERS)}
VITALS = "/api/v1/health/vitals"


class World:
    def __init__(self, app):
        self.app, self.db = app, app.extensions["preventvital"].db.session_factory
        self.doctor = staff(app, lambda: Api(app), "clinician", "study-doctor@example.test")
        self.admin = staff(app, lambda: Api(app), "admin", "study-admin@example.test")

    def invite(self, email, **kw):
        return self.doctor.post(f"{AP}/invitations", {"email": email, "screened": True, **kw})

    def join(self, email="one@pilot.test", **kw) -> Api:
        """Invitation, account, enrolment."""
        code = self.invite(email).get_json()["invitation"]["code"]
        api = Api(self.app)
        assert api.post("/api/v1/auth/register", {"email": email, "invitation_code": code}).status_code == 202
        r = api.post("/api/v1/auth/register/confirm", {"token": api.mailed_token(email), "password": PASSWORD})
        assert r.status_code == 201, r.get_json()
        for p in ("health_data_storage", "health_tracking"):
            assert api.grant(p).status_code == 201
        api.enrolled = api.post(f"{P}/enrolment", {**BODY, **kw})
        return api


@pytest.fixture()
def world(make_app):  # noqa: F811
    return World(make_app(**ON))


# ------------------------------------------------------------------------------------------------ settings
def test_the_pilot_is_off_and_has_no_value_for_real_people(monkeypatch):
    cfg = load_config("testing")
    assert cfg["PILOT_MODE"] == "off" and cfg["PILOT_CAPABILITIES"] == () and cfg["SERVICE_SUSPENDED"] is False
    for value in ("on", "live", "real", "production", "SYNTHETIC", "1"):
        monkeypatch.setenv("PREVENTVITAL_PILOT_MODE", value)
        with pytest.raises(ConfigError):
            load_config("testing")
    monkeypatch.setenv("PREVENTVITAL_PILOT_MODE", "synthetic")
    assert load_config("testing")["PILOT_MODE"] == "synthetic"
    set_env(monkeypatch)
    with pytest.raises(ConfigError):
        load_config("production")


@pytest.mark.parametrize("caps,ok", [("health_tracking", True), ("health_tracking, vital_score", True), ("everything", False),
                                     ("diagnosis", False), ("emergency_signposting", False)])
def test_the_capabilities_of_a_pilot_are_checked(monkeypatch, caps, ok):
    monkeypatch.setenv("PREVENTVITAL_PILOT_CAPABILITIES", caps)
    if ok:
        assert load_config("testing")["PILOT_CAPABILITIES"][0] == "health_tracking"
    else:
        with pytest.raises(ConfigError):
            load_config("testing")


def test_nothing_of_the_pilot_works_while_it_is_off(make_app):  # noqa: F811
    w = World(make_app())
    assert w.invite("one@pilot.test").get_json()["code"] == "pilot_off"
    api = Api(w.app)
    api.register()                                                    # registration as always
    assert api.post(f"{P}/enrolment", BODY).get_json()["code"] == "pilot_off"
    assert api.get(f"{P}/status").get_json() == {"mode": "off", "participation": None, "study_number": None, "eligibility": None}


# ------------------------------------------------------------------------------------------------ invitation
def test_only_an_invited_address_gets_an_account(world):
    code = world.invite("one@pilot.test").get_json()["invitation"]["code"]
    api = Api(world.app)
    for body in ({"email": "one@pilot.test"}, {"email": "one@pilot.test", "invitation_code": "guess"},
                 {"email": "other@pilot.test", "invitation_code": code}, {"email": "one@pilot.test", "invitation_code": 5}):
        assert api.post("/api/v1/auth/register", body).get_json()["code"] == "invitation_required"
    world.app.extensions["preventvital"].limiter.reset()              # wrong codes also count for the limit of an address
    ok = {"email": "one@pilot.test", "invitation_code": code}
    assert api.post("/api/v1/auth/register", ok).status_code == 202
    assert api.post("/api/v1/auth/register/confirm", {"token": api.mailed_token("one@pilot.test"), "password": PASSWORD}).status_code == 201
    assert Api(world.app).post("/api/v1/auth/register", ok).get_json()["code"] == "invitation_required"       # one use


@pytest.mark.parametrize("ended", ["revoked", "expired"])
def test_an_ended_invitation_opens_nothing_even_after_the_mail_was_sent(world, ended):
    inv = world.invite("one@pilot.test").get_json()["invitation"]
    api = Api(world.app)
    assert api.post("/api/v1/auth/register", {"email": "one@pilot.test", "invitation_code": inv["code"]}).status_code == 202
    if ended == "revoked":
        assert world.admin.post(f"{AP}/invitations/{inv['id']}/revoke", {}).status_code == 200
    else:
        with world.db() as s:
            s.execute(update(PilotInvitation).values(expires_at=utcnow() - timedelta(minutes=1)))
            s.commit()
    r = api.post("/api/v1/auth/register/confirm", {"token": api.mailed_token("one@pilot.test"), "password": PASSWORD})
    assert r.get_json()["code"] == "invitation_required"
    with world.db() as s:
        assert s.scalar(select(User).where(User.email == "one@pilot.test")) is None                      # nothing half made


def test_who_can_invite_and_whom(world):
    assert world.admin.post(f"{AP}/invitations", {"email": "a@pilot.test", "screened": True}).status_code == 403
    assert world.invite("a@pilot.test", screened=False).get_json()["code"] == "screening_required"
    for real in ("person@gmail.com", "person@hospital.in", "a@test.com", "example.com@gmail.com"):
        assert world.invite(real).get_json()["code"] == "synthetic_people_only", real
    assert world.invite("a@pilot.test").status_code == 201
    assert world.invite("a@pilot.test").get_json()["code"] == "already_invited"
    with world.db() as s:                                             # neither the address nor the code is stored
        row = s.scalar(select(PilotInvitation))
        assert "a@pilot.test" not in str({c.key: getattr(row, c.key) for c in PilotInvitation.__mapper__.column_attrs})


# ------------------------------------------------------------------------------------------------ eligibility
@pytest.mark.parametrize("change", [{"age": 17}, {"age": 76}, *[{"answers": {**RIGHT, k: not v}} for k, v in RIGHT.items()]])
def test_every_criterion_is_enforced_and_nothing_about_it_is_kept(world, change):
    api = world.join(**change)
    r = api.enrolled.get_json()
    assert (api.enrolled.status_code, r["code"]) == (403, "not_eligible") and "112" in r["error"] and "14416" in r["error"]
    assert api.post(VITALS, bp()).get_json()["code"] == "pilot_participants_only"
    with world.db() as s:
        assert s.scalar(select(PilotParticipant)) is None
        log = s.scalar(select(AuditEvent).where(AuditEvent.action == "pilot.enrol"))
        assert (log.outcome, log.details) == ("denied", {"error_code": "not_eligible"})


@pytest.mark.parametrize("change,code", [
    ({"consent": False}, "consent_required"), ({"consent": "yes"}, "consent_required"), ({"consent_version": "old"}, "consent_required"),
    ({"answers": {}}, "invalid_field"), ({"answers": {**RIGHT, "extra": True}}, "invalid_field"),
    ({"answers": {**RIGHT, "has_doctor": 1}}, "invalid_field"), ({"age": "40"}, "invalid_field"), ({"age": True}, "invalid_field")])
def test_incomplete_answers_are_not_a_yes(world, change, code):
    assert world.join(**change).enrolled.get_json()["code"] == code


def test_the_criteria_are_a_proposal_and_never_ask_about_a_crisis():
    assert CRITERIA["status"] == "proposed_not_approved"
    asked = " ".join(q["text"] for q in CRITERIA["self_declared"]).lower()
    assert "suicid" not in asked and "crisis" not in asked
    protocol = Path("docs/clinical/phase15/PILOT_PROTOCOL.md").read_text(encoding="utf-8")
    assert "18" in protocol and "75" in protocol


# ------------------------------------------------------------------------------------------------ participation
def test_a_participant_gets_the_pilot_capabilities_and_nothing_else(world):
    api = world.join()
    assert api.enrolled.status_code == 201, api.enrolled.get_json()
    assert api.post(VITALS, bp()).status_code == 201
    r = api.get("/api/v1/vital-score")                                # not part of this pilot
    assert (r.status_code, r.get_json()["reason"]) == (403, "not_in_pilot")
    assert Api(world.app).client.post("/api/chat", json={"message": "hello"}).status_code == 403             # MediBot is not either
    r = Api(world.app).client.post("/api/chat", json={"message": "I have crushing chest pain"})
    assert r.status_code == 200 and "112" in r.get_data(as_text=True)                                       # but emergencies are
    assert api.post(f"{P}/enrolment", BODY).get_json()["code"] == "already_decided"


def test_the_pilot_never_opens_a_release_gate(world, monkeypatch):
    api = world.join()
    monkeypatch.setitem(world.app.extensions["preventvital"].cfg, "ENV_NAME", "production")
    r = api.post(VITALS, bp())
    assert (r.status_code, r.get_json()["reason"]) == (403, "release_gate_not_passed")


def test_staff_accounts_are_no_participants(world):
    assert world.doctor.post(VITALS, bp()).get_json()["code"] == "pilot_participants_only"
    assert world.doctor.post(f"{P}/enrolment", BODY).get_json()["code"] == "invitation_required"


# ------------------------------------------------------------------------------------------------ withdrawal
def test_withdrawal_works_at_once_and_keeps_the_records(world, monkeypatch):
    api = world.join()
    assert api.post(VITALS, bp()).status_code == 201
    r = api.post(f"{P}/withdrawal", {})
    assert r.status_code == 200 and "112" in r.get_json()["message"]
    assert api.post(VITALS, bp()).get_json()["code"] == "pilot_participants_only"
    assert len(api.get(VITALS).get_json()["observations"]) == 1                                             # still there
    assert api.post("/api/v1/me/export", {"password": PASSWORD}).get_json()["records"]["pilot_participants"][0]["status"] == "withdrawn"
    assert api.post(f"{P}/enrolment", BODY).get_json()["code"] == "already_decided"                         # no quiet way back
    assert api.post(f"{P}/withdrawal", {}).status_code == 200                                               # twice is fine
    assert api.get("/api/v1/me/export").status_code == 405


def test_withdrawal_works_when_the_pilot_is_off_or_the_service_is_suspended(world, monkeypatch):
    cfg = world.app.extensions["preventvital"].cfg
    a, b = world.join("a@pilot.test"), world.join("b@pilot.test")
    monkeypatch.setitem(cfg, "PILOT_MODE", "off")
    assert a.post(f"{P}/withdrawal", {}).status_code == 200
    monkeypatch.setitem(cfg, "SERVICE_SUSPENDED", True)
    assert b.post(f"{P}/withdrawal", {}).status_code == 200


def test_staff_can_exclude_with_a_coded_reason(world):
    api = world.join()
    number = api.enrolled.get_json()["study_number"]
    assert api.post(f"{AP}/participants/{number}/exclude", {"reason": "safety"}).status_code == 403
    assert world.doctor.post(f"{AP}/participants/{number}/exclude", {"reason": "had a heart attack"}).status_code == 400
    assert world.doctor.post(f"{AP}/participants/{number}/exclude", {"reason": "safety"}).get_json()["participation"] == "excluded"
    assert api.post(VITALS, bp()).get_json()["code"] == "pilot_participants_only"
    seen = world.admin.get(AP).get_json()
    assert seen["participants"] == {"enrolled": 0, "withdrawn": 0, "excluded": 1} and seen["real_participants_possible"] is False


def test_erasure_unlinks_the_person_from_the_study_number(world):
    from preventvital.privacy.erasure import erase_account
    api = world.join()
    number = api.enrolled.get_json()["study_number"]
    with world.app.app_context(), world.db() as s:
        erase_account(s, s.scalar(select(User).where(User.email == "one@pilot.test")))
        s.commit()
        row, inv = s.get(PilotParticipant, number), s.scalar(select(PilotInvitation))
        assert (row.user_id, row.status, inv.used_by, inv.email_hash) == (None, "withdrawn", None, "erased")


def test_every_step_is_in_the_audit_log(world):
    world.join().post(f"{P}/withdrawal", {})
    with world.db() as s:
        seen = {e.action for e in s.scalars(select(AuditEvent)) if e.action.startswith("pilot.")}
    assert seen == {"pilot.invite", "pilot.enrol", "pilot.withdraw"}


# ------------------------------------------------------------------------------------------------ at the same moment
def _race(world):
    from preventvital.core.errors import ApiError
    from preventvital.pilot import service
    world.invite("race@pilot.test")
    cfg, gate, won = world.app.extensions["preventvital"].cfg, Barrier(4), []

    def use(i):
        with world.app.app_context(), world.db() as s:
            gate.wait()
            try:
                service.claim(s, cfg, "race@pilot.test", f"{i:032d}")
                s.commit()
                won.append(i)
            except (ApiError, Exception):  # noqa: B014 - a lock error is a loss as well
                s.rollback()
    threads = [Thread(target=use, args=(i,)) for i in range(4)]
    [t.start() for t in threads]
    [t.join(30) for t in threads]
    assert len(won) == 1


def test_an_invitation_is_used_once_at_the_same_moment(world):
    _race(world)


def test_an_invitation_is_used_once_at_the_same_moment_on_postgres(pg_app):  # noqa: F811
    pg_app.extensions["preventvital"].cfg.update(ON)
    _race(World(pg_app))


def test_a_participant_reads_only_their_own_record_and_the_contact_is_shown_only_when_set(make_app):  # noqa: F811
    w = World(make_app(**ON, PILOT_CONTACT="Study desk (invented), +91 00000 00000"))
    one, two = w.join("one@pilot.test"), w.join("two@pilot.test")
    a, b = one.get(f"{P}/status").get_json(), two.get(f"{P}/status").get_json()
    assert a["study_number"] != b["study_number"] and a["contact"] == "Study desk (invented), +91 00000 00000"
    assert set(a["record"]) == {"enrolled_at", "ended_at", "ended_by", "consent_version", "criteria_version"}
    assert a["record"]["consent_version"] == CRITERIA["consent_version"] and a["record"]["ended_at"] is None
    assert one.get(f"{P}/status?study_number={b['study_number']}").get_json() == a     # nothing selects another person's row
    assert two.post(f"{P}/withdrawal", {}).status_code == 200
    ended = two.get(f"{P}/status").get_json()
    assert ended["participation"] == "withdrawn" and ended["record"]["ended_by"] == "participant" and ended["record"]["ended_at"]
    assert one.get(f"{P}/status").get_json() == a                                     # the other participation is untouched
    w.app.extensions["preventvital"].cfg["PILOT_CONTACT"] = ""
    assert one.get(f"{P}/status").get_json()["contact"] is None
    assert Api(w.app).get(f"{P}/status").status_code == 401


def test_the_pilot_contact_is_one_short_line(monkeypatch):
    monkeypatch.setenv("PREVENTVITAL_PILOT_CONTACT", "  Study desk (invented)  ")
    assert load_config("testing")["PILOT_CONTACT"] == "Study desk (invented)"
    for bad in ("x" * 201, "line one\nline two"):
        monkeypatch.setenv("PREVENTVITAL_PILOT_CONTACT", bad)
        with pytest.raises(ConfigError):
            load_config("testing")
