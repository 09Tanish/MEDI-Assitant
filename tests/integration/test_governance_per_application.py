"""SEP-5: capabilities, gates, claims, intended uses and the emergency stop name the application they are about, and a
decision for one application never opens anything of the other."""
import copy

import pytest
import sqlalchemy as sa
from flask import current_app

from preventvital.assurance import access, registry, suspension
from preventvital.assurance.gates import release_problem
from preventvital import migrate
from preventvital.core.errors import ApiError
from preventvital.models import User
from tests.assurance.helpers import pass_all_gates
from tests.integration.test_content_release_policy import CHAT_MEMORY, MEMORY, _world, world  # noqa: F401

PV, BOT = registry.APPLICATIONS
R = registry.get()


def _parts():
    return [copy.deepcopy(x) for x in (R.intended_uses, list(R.gates.values()), list(R.capabilities.values()), R.claims, R.hazards)]


def test_every_entry_names_its_application_and_nothing_was_closed():
    assert R.intended_uses[PV]["product"] != R.intended_uses[BOT]["product"]
    assert all(R.intended_uses[a]["status"] == "draft" for a in (PV, BOT))
    assert "medibot" not in R.intended_uses[PV]["intended_purpose"].lower() and "VITA" not in R.intended_uses[BOT]["intended_purpose"]
    assert R.application_of("medibot_general_chat") == R.application_of(CHAT_MEMORY) == BOT and R.application_of(MEMORY) == PV
    assert R.application_of("emergency_signposting") == "both" and R.application_of("nobody knows") is None
    assert len(R.hazards) == 83 and {h["status"] for h in R.hazards} == {"open"}
    assert {h["application"] for h in R.hazards} == {"not_assigned"}        # the safety officer's work, nobody else's


@pytest.mark.parametrize("change, message", [
    (lambda u, g, c, cl, h: c[0].pop("application"), "application must be"),
    (lambda u, g, c, cl, h: c[0].update(application="both"), "never of both"),
    (lambda u, g, c, cl, h: cl[0].update(application="preventvital"), "must name the application"),
    (lambda u, g, c, cl, h: h[0].update(application="medibot"), "only the safety officer"),
    (lambda u, g, c, cl, h: u.pop("medibot"), "medibot needs its own"),
    (lambda u, g, c, cl, h: u.update(medibot=u["preventvital"]), "medibot needs its own"),
])
def test_an_entry_without_a_clear_owner_is_refused(change, message):
    parts = _parts()
    assert registry.validate(*parts) == []
    change(*parts)
    assert any(message in e for e in registry.validate(*parts))


def test_a_new_intended_use_of_one_application_makes_only_its_own_decisions_old():
    uses = copy.deepcopy(R.intended_uses)
    uses[BOT]["version"] = "synthetic"
    other = registry.Registry(uses, R.gates, R.capabilities, R.claims, R.hazards, "x")
    changed = {c for c in R.capabilities if other.capability_fingerprint(c) != R.capability_fingerprint(c)}
    assert changed == {c for c, v in R.capabilities.items() if v["application"] in (BOT, "both")}


@pytest.mark.parametrize("opened, closed", [(MEMORY, CHAT_MEMORY), (CHAT_MEMORY, MEMORY)])
def test_released_saving_of_one_application_leaves_the_other_locked(world, opened, closed):  # noqa: F811
    with world.db() as s:
        assert {release_problem(s, _cfg(world), c) for c in (opened, closed)} == {"release_gate_not_passed"}      # both begin closed
    pass_all_gates(world.app, opened)          # SYNTHETIC
    with world.db() as s:
        assert release_problem(s, _cfg(world), opened) is None
        assert release_problem(s, _cfg(world), closed) == "release_gate_not_passed"


def _cfg(w):
    return w.app.extensions["preventvital"].cfg


def _people(s):
    out = []
    for n in (1, 2):
        u = User(email=f"stop{n}@example.test", password_hash="x")
        s.add(u)
        s.flush()
        out.append(type("Person", (), {"id": u.id, "role_names": {"admin"}})())
    return out


@pytest.mark.parametrize("stop, state", [(PV, {PV: True, BOT: False}), (BOT, {PV: False, BOT: True}), ("both", {PV: True, BOT: True})])
def test_a_stop_of_one_application_stops_only_that_one(app, stop, state):
    s = app.extensions["preventvital"].db.session_factory()
    cfg = app.extensions["preventvital"].cfg
    one, two = _people(s)
    suspension.change(s, one, "suspend", "SYNTHETIC", stop)
    assert suspension.stopped(s, cfg) == state and suspension.status(s, cfg)["applications"] == state
    assert suspension.suspended(s, cfg) and suspension.suspended(s, cfg, "unknown")            # a doubt closes
    s.commit()
    with app.app_context():
        assert (access.capability_problem(s, cfg, MEMORY) == "service_suspended") is state[PV]
        assert (access.capability_problem(s, cfg, CHAT_MEMORY) == "service_suspended") is state[BOT]
        c = current_app.test_client()
        for text, kind in (("hello", None), ("I have crushing chest pain", "emergency")):
            r = c.post("/api/chat", json={"message": text})
            assert r.status_code == (503 if state[BOT] and kind is None else 200)
            assert kind is None or r.get_json()["response"]["type"] == "emergency"
    with pytest.raises(ApiError, match="Another administrator"):
        suspension.change(s, one, "resume", "SYNTHETIC", "both")
    suspension.change(s, two, "resume", "SYNTHETIC", stop)
    assert suspension.stopped(s, cfg) == {PV: False, BOT: False}


def test_starting_one_application_leaves_the_other_stopped(app):
    s, cfg = app.extensions["preventvital"].db.session_factory(), app.extensions["preventvital"].cfg
    one, two = _people(s)
    suspension.change(s, one, "suspend", "SYNTHETIC")                    # both, as before
    suspension.change(s, two, "resume", "SYNTHETIC", BOT)
    assert suspension.stopped(s, cfg) == {PV: True, BOT: False}
    with pytest.raises(ApiError, match="not suspended"):
        suspension.change(s, two, "resume", "SYNTHETIC", BOT)
    with pytest.raises(ApiError, match="must be both"):
        suspension.change(s, two, "suspend", "SYNTHETIC", "everything")
    assert suspension.stopped(s, {**cfg, "SERVICE_SUSPENDED": True}) == {PV: True, BOT: True}       # the server setting means both


def test_older_entries_count_for_both_and_the_way_back_opens_nothing(tmp_path):
    url = f"sqlite:///{tmp_path / 'old.db'}"
    migrate.upgrade(url)
    engine = sa.create_engine(url)
    row = "INSERT INTO service_controls (action, application, reason, actor_user_id, created_at) VALUES ('{}','{}','x','y','2026-12-28')"
    with engine.begin() as c:
        c.execute(sa.text("INSERT INTO service_controls (action, reason, actor_user_id, created_at) VALUES ('suspended','x','y','2026-12-27')"))
        assert c.execute(sa.text("SELECT application FROM service_controls")).scalar() == "both"
        c.execute(sa.text(row.format("resumed", "medibot")))
    with pytest.raises(RuntimeError, match="still stopped"):
        migrate.downgrade(url, "0024")
    with engine.begin() as c:
        c.execute(sa.text(row.format("suspended", "both")))
    migrate.downgrade(url, "0024")
    with engine.begin() as c:
        assert c.execute(sa.text("SELECT action FROM service_controls ORDER BY seq DESC")).scalar() == "suspended"
