"""UX-15: appointments, reminders and questions are the user's own, encrypted, revocable notes."""
from datetime import timedelta

import pytest
from sqlalchemy import text

from preventvital.core.db import utcnow

from .conftest import E

CARE = f"{E}/care"


def when(days):
    return (utcnow() + timedelta(days=days)).isoformat()


@pytest.fixture()
def user(api):
    api.register()
    api.grant("health_data_storage")
    api.grant("care_planning")
    return api


def _withdraw(client, purpose):
    return client.post(f"/api/v1/me/consents/{purpose}/withdraw", {})


def make(client, **kw):
    return client.post(CARE, {"kind": "appointment", "title": "Eye check", "due_at": when(7), **kw})


def test_needs_its_own_consent(api):
    assert api.get(CARE).status_code == 401
    api.register()
    api.grant("health_data_storage")
    api.grant("health_tracking")  # a tracking grant does not cover appointments
    r = make(api)
    assert r.status_code == 403 and r.get_json()["code"] == "consent_required"


def test_create_list_change_delete(user):
    r = make(user, place="Clinic", notes="Bring glasses")
    assert r.status_code == 201
    item = r.get_json()["item"]
    assert item["recorded_by"] == "you" and item["status"] == "planned" and not item["past_due"]
    assert user.patch(f"{CARE}/{item['id']}", {"status": "done"}).get_json()["item"]["title"] == "Eye check"
    listing = user.get(CARE).get_json()
    assert [i["status"] for i in listing["items"]] == ["done"] and "does not send alerts" in listing["note"]
    assert user.delete(f"{CARE}/{item['id']}").status_code == 200
    assert user.get(CARE).get_json()["items"] == []


@pytest.mark.parametrize("bad", [
    {"kind": "prescription"}, {"title": ""}, {"title": "x" * 161}, {"due_at": None}, {"due_at": "tomorrow"},
    {"due_at": "2026-12-30T10:00:00"}, {"due_at": "0001-01-01T00:00:00+14:00"}, {"due_at": "2099-01-01T00:00:00Z"},
    {"status": "overdue"}, {"dose": "5 mg"}, {"notes": ["x"]}])
def test_refuses_invalid_input(user, bad):
    assert make(user, **bad).status_code == 400


def test_a_question_needs_no_date_but_an_appointment_keeps_one(user):
    assert user.post(CARE, {"kind": "question", "title": "Ask about my iron result"}).status_code == 201
    i = make(user).get_json()["item"]["id"]
    assert user.patch(f"{CARE}/{i}", {"due_at": None}).status_code == 400
    assert user.patch(f"{CARE}/{i}", {"kind": "question"}).status_code == 400


def test_other_users_get_404(user, new_api):
    i = make(user).get_json()["item"]["id"]
    other = new_api()
    other.register(email="other-care@example.org")
    other.grant("health_data_storage")
    other.grant("care_planning")
    assert other.patch(f"{CARE}/{i}", {"status": "done"}).status_code == 404
    assert other.delete(f"{CARE}/{i}").status_code == 404
    assert other.get(CARE).get_json()["items"] == []


def test_stored_encrypted_and_erased_on_withdrawal(user, db_session):
    make(user, title="Secret clinic visit")
    raw = db_session.execute(text("SELECT record FROM care_items")).scalar()
    assert "Secret" not in raw
    db_session.rollback()
    assert _withdraw(user, "care_planning").status_code in (200, 201)
    assert db_session.execute(text("SELECT count(*) FROM care_items")).scalar() == 0


def test_emergency_words_in_a_note_show_the_emergency_card(user):
    r = make(user, notes="I have crushing chest pain and cannot breathe right now")
    assert r.status_code == 201 and r.get_json()["emergency"]


def test_audit_holds_no_text(user, db_session):
    make(user, title="Very private title")
    rows = db_session.execute(text("SELECT details FROM audit_events WHERE action='care.item.create'")).all()
    assert rows and "private" not in str(rows)
