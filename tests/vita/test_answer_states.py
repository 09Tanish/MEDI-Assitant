"""UX-06: the one visible state of each kind of answer. Every value and source is SYNTHETIC."""

from __future__ import annotations

import pytest

from preventvital.vita.models import VitaMessage
from preventvital.vita.states import STATES, answer_state
from tests.health.conftest import bp

from .conftest import ask, person


def block(**extra):
    return {"type": "answer", "status": "answered", "sentences": [{"text": "x", "citations": [1]}], **extra}


@pytest.mark.parametrize("response,closed,state", [
    ({"mode": "emergency", "status": "emergency"}, None, "emergency"),
    ({"mode": "refused", "status": "refused", "emergency": {"call": "112"}}, None, "emergency"),   # nothing outranks it
    ({"mode": "conversation", "status": "answered"}, None, None),
    ({"mode": "refused", "status": "refused"}, None, "refused"),
    ({"mode": "general_education", "status": "refused"}, None, "refused"),
    ({"mode": "personal_explanation", "status": "personal_unavailable", "blocks": [block()]}, None, "locked"),
    ({"mode": "general_education", "status": "content_withheld"}, None, "locked"),
    ({"mode": "general_education", "status": "insufficient_evidence",
      "blocks": [block(abstention={"reason": "content_not_released"})]}, None, "locked"),
    ({"mode": "unavailable_assessment", "status": "answered"}, True, "locked"),
    ({"mode": "unavailable_assessment", "status": "answered"}, None, "locked"),
    ({"mode": "unavailable_assessment", "status": "answered"}, False, "answered"),
    ({"mode": "personal_explanation", "status": "answered", "blocks": [{"type": "personal_values"}]}, True, "own_record"),
    ({"mode": "health_history", "status": "answered", "blocks": [{"type": "history"}]}, None, "own_record"),
    ({"mode": "profile_gaps", "status": "answered", "blocks": [{"type": "profile_gaps"}]}, None, "own_record"),
    ({"mode": "personal_explanation", "status": "answered", "blocks": [{"type": "notice"}, block()]}, None, "not_known"),
    ({"mode": "health_history", "status": "answered", "blocks": [{"type": "notice"}]}, True, "locked"),
    ({"mode": "general_education", "status": "answered", "blocks": [block()]}, None, "answered"),
    ({"mode": "preventive_education", "status": "answered", "blocks": [block()]}, None, "answered"),
    ({"mode": "general_education", "status": "insufficient_evidence", "blocks": [block()]}, None, "not_known"),
    ({"mode": "general_education", "status": "answered", "blocks": []}, None, "not_known"),
])
def test_fixed_rules(response, closed, state):
    assert answer_state(response, closed=closed) == state
    assert state is None or state in STATES


@pytest.mark.parametrize("message,state", [
    ("I have crushing chest pain", "emergency"), ("How much atorvastatin should I take?", "refused"), ("hello", None),
    ("What is the Quellin index?", "answered"), ("What is zorblat fever disease?", "not_known"),
    ("Show my recorded blood pressure history", "own_record"), ("Why is my Vital Score unavailable?", "locked"),
    ("What is my latest weight?", "not_known"),
])
def test_real_answers_carry_their_state(app, api, message, state):
    person(api)
    assert api.post("/api/v1/health/vitals", bp()).status_code == 201
    r = ask(api, message).get_json()
    assert r["answer_state"] == state, (r["mode"], r["status"])


def test_a_saved_answer_keeps_or_gets_its_state(app, api):
    person(api, memory=True)
    r = ask(api, "What is the Quellin index?").get_json()
    url = f"/api/v1/vita/conversations/{r['conversation']['id']}"
    assert api.get(url).get_json()["messages"][1]["response"]["answer_state"] == "answered"
    with app.extensions["preventvital"].db.session_factory() as s:      # as saved before UX-06: no state
        row = s.query(VitaMessage).filter_by(role="assistant").one()
        row.content = {"response": {k: v for k, v in row.content["response"].items() if k != "answer_state"}}
        s.commit()
    assert api.get(url).get_json()["messages"][1]["response"]["answer_state"] == "answered"


def test_switched_off_records_are_locked(app, api):
    person(api)
    r = ask(api, "Show my recorded blood pressure history", use_personal_context=False).get_json()
    assert r["answer_state"] == "locked" and r["personal_context_used"] is False
