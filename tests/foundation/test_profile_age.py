"""An age is used in calculations for 12 months after it was given (AUD-04-004)."""
from datetime import date, timedelta

import pytest

from preventvital.core.db import get_session, transaction, utcnow
from preventvital.accounts import profile_age as P
from preventvital.models import UserProfile

URL = "/api/v1/me/profile"
TODAY = date(2026, 12, 23)


@pytest.mark.parametrize("given,state", [
    ("2026-12-23", P.CURRENT), ("2025-12-23", P.CURRENT), ("2025-12-22", P.OUTDATED), ("2019-01-01", P.OUTDATED),
    ("2026-12-24", P.UNDATED), (None, P.UNDATED), ("yesterday", P.UNDATED)])
def test_age_state(given, state):
    h = {"age": 54, "age_recorded_on": given}
    assert P.age_state(h, TODAY) == state
    assert P.usable_age(h, TODAY) == (54 if state == P.CURRENT else None)


@pytest.mark.parametrize("health", [None, {}, {"sex": "male"}, {"age": True}, {"age": "54"}])
def test_no_age_is_missing_not_outdated(health):
    assert P.age_state(health, TODAY) == P.MISSING and P.usable_age(health, TODAY) is None


@pytest.fixture()
def person(api):
    api.register()
    api.grant("health_data_storage")
    return api


def store(app, **health):
    """Write the profile as an older version of the application or an earlier year left it."""
    with app.app_context(), transaction() as s:
        s.query(UserProfile).one().health_data = health


def test_the_server_records_the_day_and_a_client_cannot(person):
    r = person.put(URL, {"age": 54, "sex": "male"}).get_json()["profile"]
    assert r["health"]["age_recorded_on"] == utcnow().date().isoformat() and r["age_status"] == "current"
    assert person.put(URL, {"age": 54, "age_recorded_on": "2030-01-01"}).status_code == 400
    assert person.put(URL, {"age": 54, "age_confirmed": "yes"}).status_code == 400


def test_an_unchanged_age_keeps_its_day_until_it_is_confirmed_or_changed(person, app):
    person.put(URL, {"age": 54})
    old = (utcnow().date() - timedelta(days=400)).isoformat()
    store(app, age=54, age_recorded_on=old)
    r = person.get(URL).get_json()["profile"]
    assert r["age_status"] == P.OUTDATED and "enter your age again" in r["age_status_text"]
    r = person.put(URL, {"age": 54, "allergies": "synthetic"}).get_json()["profile"]          # another field saved
    assert r["health"]["age_recorded_on"] == old and r["age_status"] == P.OUTDATED
    r = person.put(URL, {"age": 54, "age_confirmed": True}).get_json()["profile"]
    assert r["age_status"] == "current" and r["age_status_text"] is None
    store(app, age=54, age_recorded_on=old)
    assert person.put(URL, {"age": 55}).get_json()["profile"]["age_status"] == "current"


def test_an_age_stored_before_this_rule_is_not_used(person, app):
    person.put(URL, {"age": 54})
    store(app, age=54)
    assert person.get(URL).get_json()["profile"]["age_status"] == P.UNDATED
    r = person.put(URL, {"age": 54}).get_json()["profile"]                                    # still not a confirmation
    assert r["age_status"] == P.UNDATED and "age_recorded_on" not in r["health"]


@pytest.mark.parametrize("days,used", [(10, True), (366, False), (4000, False), (None, False)])
def test_no_service_uses_an_age_given_more_than_twelve_months_ago(person, app, days, used):
    from preventvital.cardio.assessment import collect_inputs
    from preventvital.health.integration import who_cvd_readiness
    from preventvital.interpretation.service import population
    person.put(URL, {"age": 54, "sex": "male"})
    given = {} if days is None else {"age_recorded_on": (utcnow().date() - timedelta(days=days)).isoformat()}
    store(app, age=54, sex="male", **given)
    with app.app_context():
        s = get_session()
        uid = s.query(UserProfile).one().user_id
        pop, cardio, who = population(s, uid), collect_inputs(s, uid), who_cvd_readiness(s, uid)
    assert pop["age_years"] == (54 if used else None) and pop["sex"] == "male"
    assert cardio["age"]["status"] == who["inputs"]["age"]["status"] == ("available" if used else "not_usable")
    assert ("age" in who["laboratory_model_inputs_recorded"]) is used
    if used:
        assert cardio["age"]["age_days"] == days
    else:
        assert "value" not in cardio["age"] and "enter your age again" in who["inputs"]["age"]["note"]


def test_every_reader_of_the_stored_age_goes_through_the_rule():
    """A new consumer must use accounts/profile_age.py: no other module may read the age out of the stored health data."""
    import re
    from pathlib import Path
    root = Path(__file__).parents[2] / "preventvital"
    allowed = {"accounts/profile_age.py", "api/me.py"}
    hits = [f"{p.relative_to(root)}: {ln.strip()}" for p in root.rglob("*.py") if str(p.relative_to(root)) not in allowed
            for ln in p.read_text(encoding="utf-8").splitlines()
            if re.search(r"""\b(hd|health|health_data)\b[^#]*(\.get\(|\[)["']age["']""", ln)]
    assert hits == []
