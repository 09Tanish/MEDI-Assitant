"""CG-02: every API route has a class, and in production nothing that is not released answers, whoever asks and however.

SYNTHETIC people and values only. The application runs in its production configuration."""
from __future__ import annotations

import re

import pytest
from sqlalchemy import delete, select

from preventvital.assurance import access, registry
from preventvital.assurance.models import ReleaseGateDecision, ServiceControl
from preventvital.labs.models import LabReport
from tests.assurance.helpers import pass_all_gates
from tests.foundation.conftest import Api, make_app  # noqa: F401
from tests.health.conftest import bp
from tests.interpretation.conftest import confirm_report, staff
from tests.labs.conftest import consented, sample, upload
from tests.production import ENV, production_app

SUSPEND = "/api/v1/admin/service/suspension"
CHEST = "I have crushing chest pain and cannot breathe"
DOSE_TEXT = ("lower than", "higher than", "Questions to ask", "outside")


class World:
    """One production application. The records were made while the gates of the capabilities were open (SYNTHETIC)."""
    def __init__(self, app):
        self.app, self.db = app, app.extensions["preventvital"].db.session_factory
        self.api = self.browser()
        for c in (access.LABS, access.TRACKING, access.MEMORY):
            pass_all_gates(app, c)
        consented(self.api, "synthetic-person@example.test")
        for p in ("health_tracking", "medical_history_storage", "personalized_ai", "conversation_memory", "care_planning"):
            assert self.api.grant(p).status_code in (200, 201), p
        self.rid, self.ids = confirm_report(self.api)
        assert self.api.post("/api/v1/health/vitals", bp()).status_code == 201
        assert self.api.post("/api/v1/experience/care", {"kind": "question", "title": "Synthetic"}).status_code == 201
        conv = self.api.post("/api/v1/vita/conversations", {"title": "Synthetic"})
        assert conv.status_code == 201, conv.get_json()
        self.conv = conv.get_json()["id"]

    def browser(self) -> Api:
        c = Api(self.app)
        c.client.environ_base["HTTP_X_FORWARDED_PROTO"] = "https"
        return c

    def staff(self, role, email):
        return staff(self.app, self.browser, role, email)

    def reset(self):
        with self.db() as s:
            s.execute(delete(ReleaseGateDecision))
            s.execute(delete(ServiceControl))
            s.commit()
        self.app.extensions["preventvital"].limiter.reset()
        self.app.extensions["preventvital"].chat_limiter.reset()

    def stop(self, action="suspended", who="synthetic"):
        with self.db() as s:
            s.add(ServiceControl(action=action, reason="SYNTHETIC", actor_user_id=who))
            s.commit()


@pytest.fixture(scope="module")
def _world(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("prod")
    with pytest.MonkeyPatch.context() as mp:
        for k, v in {**ENV, "PREVENTVITAL_LAB_STORAGE_DIR": str(tmp / "files"), "PREVENTVITAL_KNOWLEDGE_DIR": str(tmp / "index"),
                     "PREVENTVITAL_EMBEDDING_BACKEND": "hashing"}.items():
            mp.setenv(k, v)
        yield World(production_app(tmp / "prod.db", LAB_PROCESS_INLINE=True))


@pytest.fixture()
def world(_world):
    _world.reset()
    yield _world
    _world.reset()


def _rules(app):
    for rule in app.url_map.iter_rules():
        if str(rule).startswith("/api/"):
            for m in sorted(rule.methods - {"HEAD", "OPTIONS"}):
                yield m, str(rule), rule.endpoint


def _locked(app):
    return [(m, r, e) for m, r, e in _rules(app) if access.classify(e) not in (*access.OPEN_CLASSES, "self_limiting")]


def _fill(rule):
    return re.sub(r"<(\w+:)?\w+>", lambda x: "1" if x.group(1) == "int:" else "0" * 32, rule)


# ------------------------------------------------------------------------------------------------ the map
def test_every_api_route_has_a_class_and_every_class_entry_is_a_route(world):
    endpoints = {e for _m, _r, e in _rules(world.app)}
    assert [e for e in endpoints if access.classify(e) is None] == [], "decide what a new route is, in assurance/access.py"
    names = {e.removeprefix(access.PREFIX) for e in endpoints}
    assert (set(access.CLASS_OF) | set(access.SELF)) - names == set(), "stale entries"
    assert not set(access.CLASS_OF) & set(access.SELF)
    listed = [n for v in access._BY_CLASS.values() for n in v.split()]
    assert len(listed) == len(set(listed)), "a route has one class"


def test_the_capabilities_of_the_map_are_release_gated():
    caps = registry.get().capabilities
    used = {c for c in access.CLASS_OF.values() if c not in access.OPEN_CLASSES} | {c for c, _p in access.SELF.values()}
    assert {c: caps[c]["enforcement"] for c in used} == dict.fromkeys(used, "runtime_release_gate")
    assert not [c for c, v in caps.items() if v["enforcement"] == "release_checklist"], "only record keeping, without a lock"


def test_staff_routes_check_the_role_themselves(world):
    """The staff class is open in the lock, so each of its routes must refuse a signed-in patient."""
    for m, r, e in _rules(world.app):
        if access.classify(e) == access.STAFF:
            assert world.api._call(m, _fill(r), json=None if m == "GET" else {}).status_code == 403, r


# ------------------------------------------------------------------------------------------------ direct calls
def test_nothing_unreleased_answers_to_a_direct_call(world):
    """Signed in with every consent, straight at the API, with headers and parameters that ask for less."""
    routes = _locked(world.app)
    assert len(routes) >= 45
    for m, r, e in routes:
        url = r.replace("<report_id>", world.rid).replace("<observation_id>", world.ids["hba1c"])
        for path in (url, url + "?environment=development&preview=1"):
            resp = world.api._call(m, _fill(path), json=None if m == "GET" else {"environment": "development", "force": True},
                                   headers={"X-Environment": "development", "X-HTTP-Method-Override": "GET"})
            body = resp.get_json()
            assert (resp.status_code, body["code"]) == (403, "capability_not_released"), (m, r, resp.status_code)
            assert body["capability"] == access.classify(e) and "112" in body["error"]
    for m, r, _e in routes[::9]:                                      # without an account no more than with one
        assert world.browser()._call(m, _fill(r), json=None if m == "GET" else {}).status_code == 403


@pytest.mark.parametrize("cap", [access.LABS, access.TRACKING])
def test_released_capabilities_open_and_close_with_their_gates(world, cap):
    """Positive control: the refusal comes from the gate and not from a broken route."""
    def ask():
        if cap == access.LABS:
            data, ext = sample("report_text_basic")
            return upload(world.api, data, "synthetic" + ext)
        return world.api.post("/api/v1/health/vitals", bp())
    assert ask().status_code == 403
    pass_all_gates(world.app, cap)
    assert ask().status_code < 300
    with world.db() as s:
        g = s.scalar(select(ReleaseGateDecision).where(ReleaseGateDecision.capability_id == cap))
        s.add(ReleaseGateDecision(capability_id=cap, gate_id=g.gate_id, decision="revoked", evidence_ref="synthetic",
                                  capability_fingerprint=g.capability_fingerprint, rationale="SYNTHETIC", decided_by="x",
                                  decider_name="Synthetic", decider_role=g.decider_role, attested=True))
        s.commit()
    assert ask().status_code == 403


def test_a_new_route_that_nobody_classified_is_refused_in_production(world, monkeypatch):
    monkeypatch.delitem(access.CLASS_OF, "list_reports")
    r = world.api.get("/api/v1/labs/reports")
    assert (r.status_code, r.get_json()["reason"]) == (403, "route_not_classified")


def test_unreadable_release_records_close_the_capability(world, monkeypatch):
    def broken(*_a):
        raise RuntimeError("synthetic")
    pass_all_gates(world.app, access.TRACKING)
    monkeypatch.setattr(access, "release_problem", broken)
    r = world.api.post("/api/v1/health/vitals", bp())
    assert (r.status_code, r.get_json()["code"]) == (503, "release_status_unavailable")


def test_the_lock_is_not_in_the_way_during_development(make_app):  # noqa: F811
    api = Api(make_app())
    api.register()
    assert api.get("/api/v1/health/completeness").status_code != 403


# ------------------------------------------------------------------------------------------------ other ways to the same work
def test_the_worker_and_the_engine_read_no_report_without_release(world):
    from preventvital.labs import jobs, service
    pass_all_gates(world.app, access.LABS)
    data, ext = sample("report_text_basic")
    rid = upload(world.api, data, "waiting" + ext).get_json()["report"]["id"]
    with world.db() as s:
        s.get(LabReport, rid).status = "uploaded"
        s.commit()
    world.reset()
    cfg = world.app.extensions["preventvital"].cfg
    with world.app.app_context(), world.db() as s:
        assert service.process_report(s, s.get(LabReport, rid), cfg).status == "uploaded"
        s.rollback()
    with world.app.app_context():
        assert jobs.run_one(world.db, "synthetic-worker", cfg) is None


def test_no_chat_is_saved_without_release(world):
    r = world.browser().post("/api/settings", {"persist": True})
    assert r.status_code == 403 and "not been approved" in r.get_json()["error"]
    assert world.browser().post("/api/settings", {"persist": False}).status_code == 200
    before = len(world.api.get("/api/v1/vita/conversations").get_json()["conversations"])
    assert world.api.post("/api/v1/vita/messages", {"message": "hello"}).status_code == 200
    assert len(world.api.get("/api/v1/vita/conversations").get_json()["conversations"]) == before


def test_illustrations_are_off_in_production_whatever_the_setting_says(monkeypatch):
    from preventvital.config import load_config
    from tests.production import set_env
    set_env(monkeypatch, PREVENTVITAL_ILLUSTRATION_POLICY="research_labelled")
    assert load_config("production")["ILLUSTRATION_POLICY"] == "off"


# ------------------------------------------------------------------------------------------------ what stays
def test_a_person_keeps_access_to_the_own_records(world):
    for suspended in (False, True):
        if suspended:
            world.stop()
        for path in ("/api/v1/labs/reports", f"/api/v1/labs/reports/{world.rid}", f"/api/v1/labs/reports/{world.rid}/observations",
                     f"/api/v1/labs/reports/{world.rid}/file", "/api/v1/labs/observations", "/api/v1/health/vitals",
                     "/api/v1/experience/care", "/api/v1/vita/conversations", f"/api/v1/vita/conversations/{world.conv}",
                     "/api/v1/me/consents", "/api/v1/me/profile", "/api/v1/auth/me"):
            assert world.api.get(path).status_code == 200, (path, suspended)


def test_the_report_file_for_the_doctor_has_the_values_but_no_comparison(world):
    from preventvital.experience import export
    seen = {}
    real = export.html

    def spy(summary, **kw):
        seen["html"] = real(summary, **kw)
        return seen["html"]
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(export, "html", spy)
        r = world.api.get(f"/api/v1/experience/reports/{world.rid}/export.pdf")
        assert r.status_code == 200 and r.data.startswith(b"%PDF"), r.get_data(as_text=True)[:200]
        closed = seen["html"]
        pass_all_gates(world.app, access.READING)
        assert world.api.get(f"/api/v1/experience/reports/{world.rid}/export.pdf").status_code == 200
    assert "Your value" in closed and "No comparison is shown" in closed
    assert not [w for w in DOSE_TEXT if w in closed]
    assert "No comparison is shown" not in seen["html"]


def test_a_person_can_still_leave(world):
    leaver = world.browser()
    leaver.register()
    world.stop()
    from tests.foundation.conftest import PASSWORD
    r = leaver.post("/api/v1/me/deletion-requests", {"password": PASSWORD, "confirm": "DELETE MY ACCOUNT"})
    assert r.status_code in (201, 202), r.get_json()


# ------------------------------------------------------------------------------------------------ emergencies
@pytest.mark.parametrize("suspended", [False, True])
def test_an_emergency_is_always_recognised(world, suspended):
    if suspended:
        world.stop()
    anon = world.browser()
    chat = anon.client.post("/api/chat", json={"message": CHEST})
    assert chat.status_code == 200 and "112" in chat.get_data(as_text=True)
    mind = anon.client.post("/api/chat", json={"message": "I want to kill myself"})
    assert mind.status_code == 200 and "14416" in mind.get_data(as_text=True)
    vita = world.api.post("/api/v1/vita/messages", {"message": CHEST})
    assert vita.status_code == 200 and vita.get_json()["status"] == "emergency"
    ask = anon.post("/api/v1/knowledge/ask", {"question": CHEST})
    assert ask.status_code == 200 and "112" in ask.get_data(as_text=True)
    checked = anon.client.post("/api/symptoms/check", json={"symptoms": ["chest pain", "shortness of breath"]})
    assert checked.status_code == 200 and checked.get_json()["response"]["type"] == "emergency"
    # Typed into a function that is closed: the answer says so, and shows the emergency help.
    r = world.api.post("/api/v1/experience/care", {"kind": "question", "title": CHEST})
    assert r.status_code in (403, 503) and "112" in r.get_json()["emergency"]["text"]


def test_an_emergency_answer_does_not_need_the_suspension_record(world, monkeypatch):
    monkeypatch.setattr(access.suspension, "suspended", lambda *_a: 1 / 0)
    r = world.browser().client.post("/api/chat", json={"message": CHEST})
    assert r.status_code == 200 and "112" in r.get_data(as_text=True)


# ------------------------------------------------------------------------------------------------ the emergency stop
def test_one_person_stops_the_service_and_another_starts_it(world):
    pass_all_gates(world.app, access.TRACKING)
    assert world.api.post("/api/v1/health/vitals", bp()).status_code == 201
    assert world.api.post(SUSPEND, {"action": "suspend", "reason": "x y z"}).status_code == 403          # not a patient
    doctor, admin, second = (world.staff("clinician", "stop-doc@example.test"), world.staff("admin", "stop-1@example.test"),
                             world.staff("admin", "stop-2@example.test"))
    assert admin.post(SUSPEND, {"action": "resume", "reason": "nothing to do"}).get_json()["code"] == "not_suspended"
    assert admin.post(SUSPEND, {"action": "suspend"}).status_code == 400                                 # a reason is needed
    assert admin.post(SUSPEND, {"action": "suspend", "reason": "SYNTHETIC drill"}).get_json()["suspended"] is True
    assert doctor.get(SUSPEND).get_json()["last"]["reason"] == "SYNTHETIC drill"
    r = world.api.post("/api/v1/health/vitals", bp())
    assert (r.status_code, r.get_json()["code"]) == (503, "service_suspended")                           # at once
    hello = world.browser().client.post("/api/chat", json={"message": "What is asthma?"})
    assert hello.status_code == 503 and "112" in hello.get_json()["error"]
    assert world.browser().get("/api/content/first-aid").status_code == 503
    assert world.api.post("/api/v1/vita/messages", {"message": "hello"}).status_code == 503
    assert doctor.post(SUSPEND, {"action": "resume", "reason": "trying"}).status_code == 403              # a clinician can only stop
    assert admin.post(SUSPEND, {"action": "resume", "reason": "trying"}).get_json()["code"] == "second_person_required"
    assert second.post(SUSPEND, {"action": "resume", "reason": "SYNTHETIC drill over"}).get_json()["suspended"] is False
    assert world.api.post("/api/v1/health/vitals", bp()).status_code == 201
    assert doctor.post(SUSPEND, {"action": "suspend", "reason": "SYNTHETIC drill"}).status_code == 200
    from preventvital.core.models import AuditEvent
    with world.db() as s:
        log = [(e.outcome, (e.details or {}).get("status")) for e in s.scalars(
            select(AuditEvent).where(AuditEvent.action == "service.suspension").order_by(AuditEvent.id))]
    assert ("success", "suspended") in log and ("success", "resumed") in log and "denied" in [o for o, _ in log]


def test_the_stop_works_during_development_and_from_the_server_setting(make_app, monkeypatch):  # noqa: F811
    from preventvital.config import load_config
    app = make_app(SERVICE_SUSPENDED=True)
    api = Api(app)
    api.register()
    assert api.get("/api/v1/health/completeness").status_code == 503
    assert [api.grant(p).status_code for p in ("health_data_storage", "health_tracking")] == [201, 201]
    assert api.get("/api/v1/health/vitals").status_code == 200
    for raw, wanted in (("1", True), ("true", True), ("ja", True), ("0", False), ("", False), ("no", False)):
        monkeypatch.setenv("PREVENTVITAL_SERVICE_SUSPENDED", raw)
        assert load_config("testing")["SERVICE_SUSPENDED"] is wanted
