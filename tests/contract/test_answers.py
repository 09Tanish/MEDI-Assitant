"""Successful answers of routes that no other test asks for (audit package 6), so that each one is described. Synthetic."""
from __future__ import annotations

import pytest

from tests.health.conftest import H, user  # noqa: F401
from tests.interpretation.conftest import (  # noqa: F401
    api,
    app,
    confirmed,
    db_session,
    make_app,
    new_api,
    patient,
    staff,
)
from tests.programs import conftest as programs
from tests.risk import conftest as risk
from tests.score import conftest as score
from tests.vita.conftest import person

A = "/api/v1/admin"
CONTENT = {"item_type": "terminology", "ref": "synthetic/ref", "title": "Synthetic item", "content": {"text": "synthetic"}}


@pytest.fixture()
def admin(app, new_api):  # noqa: F811
    return staff(app, new_api, "admin", "contract-admin@example.test")


def ok(r, status=200):
    assert r.status_code == status, r.get_json()
    return r.get_json()


def test_admin_lists(admin):
    from preventvital.assurance.models import REVIEW_ITEM_TYPES
    made = admin.post(f"{A}/assurance/review-items", {**CONTENT, "item_type": sorted(REVIEW_ITEM_TYPES)[0]})
    ok(made, 201)
    page = ok(admin.get(f"{A}/assurance/review-items?page=1"))
    assert page["total"] == len(page["items"]) == 1
    assert ok(admin.get(f"{A}/assurance/review-items"))["items"] == page["items"]
    assert ok(admin.get(f"{A}/cardio/approvals"))["approvals"] == []
    ok(admin.get(f"{A}/knowledge/health"))
    ok(admin.get(f"{A}/assurance/incidents?page=1"))
    ok(admin.get(f"{A}/knowledge/documents?page=1"))


def test_retiring_an_approved_configuration_closes_it(app, new_api, admin):  # noqa: F811
    p, pol, r, c = programs.real_like(), programs.real_policy(), risk.real_like(), score.real_like()
    programs.submit_and_approve(app, new_api, "program", p)
    programs.submit_and_approve(app, new_api, "policy", pol)
    risk.submit_and_approve(app, new_api, r)
    score.submit_and_approve(app, new_api, c)
    for kind, one in (("configs", p), ("policies", pol)):
        assert len(ok(admin.get(f"{A}/programs/{kind}"))[kind]) == 1
        key = one.get("program_id") or one["policy_id"]
        done = ok(admin.post(f"{A}/programs/{kind}/{key}/versions/{one['version']}/retire"))
        assert done["configuration"]["status"] == "retired"
    assert ok(admin.post(f"{risk.ADMIN}/{r['rule_id']}/versions/{r['version']}/retire"))["rule"]["status"] == "retired"
    assert ok(admin.post(f"{score.ADMIN}/{c['formula_id']}/versions/{c['version']}/retire"))["config"]["status"] == "retired"
    # it does not open again
    assert admin.post(f"{risk.ADMIN}/{r['rule_id']}/versions/{r['version']}/retire").status_code in (400, 409)


def test_second_factor_state(admin):
    s = ok(admin.get("/api/v1/auth/second-factor"))
    assert s["next"] is None and s["recovery_codes_left"] == 10


def test_trend_for_the_data_quality_page(confirmed):  # noqa: F811
    client = confirmed[0] if isinstance(confirmed, tuple) else confirmed
    tests = {o["test_id"] for o in ok(client.get("/api/v1/labs/observations?page=1"))["observations"] if o.get("test_id")}
    for t in sorted(tests):
        assert ok(client.get(f"/api/v1/data-quality/trends/{t}"))
    assert ok(client.get("/api/v1/labs/reports?page=1"))["total"] == 1


def test_family_history_can_be_corrected_and_deleted(user):  # noqa: F811
    entry = ok(user.post(f"{H}/family-history", {"entry_type": "premature_cvd_answer", "answer": "unsure"}), 201)
    ident = (entry.get("entry") or entry)["id"]
    ok(user.patch(f"{H}/family-history/{ident}", {"entry_type": "premature_cvd_answer", "answer": "no"}))
    assert user.delete(f"{H}/family-history/{ident}").status_code in (200, 204)


def test_new_vita_conversation(api):  # noqa: F811
    client = person(api, memory=True)
    made = ok(client.post("/api/v1/vita/conversations", {"title": "Synthetic"}), 201)
    listed = ok(client.get("/api/v1/vita/conversations?page=1"))
    assert [c["id"] for c in listed["conversations"]] == [made["id"]] and listed["total"] == 1


def test_import_of_the_medibot_texts(tmp_path, make_app, new_api):  # noqa: F811
    from tests.foundation.conftest import Api
    from tests.knowledge.conftest import kconfig
    flask_app = make_app(**kconfig(tmp_path))
    client = staff(flask_app, lambda: Api(flask_app), "admin", "import@example.test")
    assert ok(client.post(f"{A}/knowledge/import-medibot"))["result"]["created"] > 0
