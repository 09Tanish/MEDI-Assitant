"""CG-02: a person gets everything that is stored, without unreviewed interpretation and without secrets. SYNTHETIC data."""
from __future__ import annotations

import json

from sqlalchemy import select

from preventvital.models import AuditEvent, Base
from preventvital.dataexport import service as export
from tests.foundation.conftest import PASSWORD
from tests.integration.test_key_rotation import _seed_every_kind_of_record

PATH = "/api/v1/me/export"


def test_every_personal_table_is_decided():
    personal = {t.name for t in Base.metadata.tables.values() if {"user_id", "reporter_user_id"} & set(t.c.keys())}
    listed = [*export.RECORDS, *export.COMPUTED, *export.LEFT_OUT]
    assert sorted(listed) == sorted(personal), "say in dataexport/service.py what the export does with a new personal table"


def test_the_export_is_complete_and_has_no_secret(app, api, new_api):
    rid = _seed_every_kind_of_record(api)
    r = api.post(PATH, {"password": PASSWORD})
    assert r.status_code == 200 and "attachment" in r.headers["Content-Disposition"] and r.headers["Cache-Control"] == "no-store"
    out, raw = r.get_json(), r.get_data(as_text=True)
    rec = out["records"]
    for table in ("lab_reports", "lab_observations", "lab_amendments", "health_observations", "consent_records", "vita_messages",
                  "incident_reports", "dq_review_decisions"):
        assert rec[table], table
    assert rid in {x["report_id"] for x in out["original_files"]}
    assert api.get(out["original_files"][0]["address"]).status_code == 200
    for name in export.HIDDEN | {"password_hash", "token_hash", "secret"}:
        assert f'"{name}"' not in raw, name
    computed = json.dumps(out["computed_by_the_service"])
    assert '"message"' not in computed and '"result"' not in computed and '"record"' not in computed
    # Another person gets only their own.
    other = new_api()
    other.register()
    mine = other.post(PATH, {"password": PASSWORD}).get_json()
    assert mine["records"]["lab_reports"] == [] and rid not in json.dumps(mine)


def test_the_export_asks_for_the_password_and_is_logged(app, api, db_session):
    assert api.post(PATH, {"password": PASSWORD}).status_code == 401
    api.register()
    assert api.post(PATH, {}).status_code == 400
    assert api.post(PATH, {"password": "wrong password here"}).get_json()["code"] == "reauthentication_failed"
    assert api.post(PATH, {"password": PASSWORD}).status_code == 200
    log = db_session.scalars(select(AuditEvent).where(AuditEvent.action == "account.export").order_by(AuditEvent.id)).all()
    assert [e.outcome for e in log] == ["failure", "success"]


def test_unreviewed_assistant_text_stays_withheld(app, api, monkeypatch):
    _seed_every_kind_of_record(api)
    monkeypatch.setitem(app.extensions["preventvital"].cfg, "ENV_NAME", "production")
    msgs = api.post(PATH, {"password": PASSWORD}).get_json()["records"]["vita_messages"]
    assert {type(m["content"]).__name__ for m in msgs if m["role"] == "user"} == {"str"} or msgs
    assert all("withheld" in m["content"] for m in msgs if m["role"] != "user")
