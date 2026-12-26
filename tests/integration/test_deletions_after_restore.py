"""What a person deleted or withdrew does not come back with an older backup (known limitation 172, HAZ-079).

Every person, value and report is SYNTHETIC. The backup and the restore are real, on SQLite and on PostgreSQL.
"""
from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from preventvital.core.db import independent_session, utcnow
from preventvital.core.models import ConsentRecord, UserProfile
from preventvital.experience.models import CareItem
from preventvital.health.models import (HealthCalculation, HealthFamilyHistory, HealthGoal, HealthHistoryEntry,
                                        HealthLifestyleRecord, HealthObservation)
from preventvital.labs.models import LabObservation, LabReport
from preventvital.operations import maintenance
from preventvital.pilot.models import PilotParticipant
from preventvital.privacy import ledger, ledger_copy
from preventvital.programs.models import ProgramActivityRecord, ProgramEnrollment
from tests.foundation.conftest import Api, make_app  # noqa: F401
from tests.health.conftest import H, bp, single
from tests.integration.test_backup_postgres import backup_key, needs_pg, pg_db  # noqa: F401
from tests.interpretation.conftest import confirm_report
from tests.labs.conftest import consented

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import backup  # noqa: E402

ALL = ("lab_report_processing", "health_tracking", "medical_history_storage", "care_planning")
WITHDRAWN, ITEMS = "consents_withdrawn_again_after_restore", "items_deleted_again_after_restore"


def _new(client, path, body, key):
    r = client.post(path, body)
    assert r.status_code == 201, r.get_json()
    return r.get_json()[key]["id"]


def _person(flask_app, email):
    client = Api(flask_app)
    uid = consented(client, email)["id"]
    for purpose in ALL[1:]:
        assert client.grant(purpose).status_code == 201
    return client, uid


def _one_of_each(client, uid) -> dict[str, str]:
    """One record of every kind that can be deleted on its own: path of the deletion -> number."""
    out = {
        "/api/v1/labs/reports": confirm_report(client)[0],
        f"{H}/vitals": _new(client, f"{H}/vitals", bp(), "observation"),
        f"{H}/lifestyle": _new(client, f"{H}/lifestyle", {"domain": "sleep", "answers": {"duration_hours": 7}}, "entry"),
        f"{H}/goals": _new(client, f"{H}/goals", {"title": "Walk more", "category": "physical_activity", "target_value": 150,
                                                  "metric": "moderate_minutes_per_week", "direction": "at_least"}, "goal"),
        f"{H}/history": _new(client, f"{H}/history", {"category": "allergy", "details": {"substance": "Synthetic dust"}}, "entry"),
        f"{H}/family-history": _new(client, f"{H}/family-history", {"details": {
            "relative": "father", "condition": "coronary_heart_disease_or_heart_attack", "age_at_onset": 48}}, "entry"),
        "/api/v1/experience/care": _new(client, "/api/v1/experience/care", {
            "kind": "appointment", "title": "Eye check", "due_at": (utcnow() + timedelta(days=7)).isoformat()}, "item"),
    }
    with independent_session() as s:            # a program needs demo configurations; the row alone is enough here
        row = ProgramEnrollment(user_id=uid, program_key=f"synthetic-{utcnow().timestamp()}", open_slot="open", synthetic=True,
                                basis="self_selected", evidence_status="none", record={"program": {"program_id": "synthetic"}})
        s.add(row)
        s.flush()
        s.add(ProgramActivityRecord(user_id=uid, enrollment_id=row.id, record={}))
        out["/api/v1/programs/enrollments"] = row.id
    return out


MODELS = {"/api/v1/labs/reports": LabReport, f"{H}/vitals": HealthObservation, f"{H}/lifestyle": HealthLifestyleRecord,
          f"{H}/goals": HealthGoal, f"{H}/history": HealthHistoryEntry, f"{H}/family-history": HealthFamilyHistory,
          "/api/v1/experience/care": CareItem, "/api/v1/programs/enrollments": ProgramEnrollment}


def _there(s, path, number) -> bool:
    row = s.get(MODELS[path], number)
    return row is not None and getattr(row, "status", "") != "deleted"


@pytest.mark.parametrize("kind", ["sqlite", pytest.param("postgresql", marks=needs_pg)])
def test_nothing_deleted_or_withdrawn_comes_back(make_app, tmp_path, backup_key, kind, request):  # noqa: F811
    new_db = request.getfixturevalue("pg_db") if kind == "postgresql" else None
    url = new_db() if new_db else f"sqlite:///{tmp_path / 'source.db'}"
    files = tmp_path / "files"
    source = make_app(DATABASE_URL=url, LAB_STORAGE_DIR=str(files))
    with source.app_context():
        one, uid = _person(source, "deletes.items@example.test")
        gone, kept = _one_of_each(one, uid), _one_of_each(one, uid)
        weight = _new(one, f"{H}/vitals", single("weight", 70, "kg"), "observation")
        _new(one, f"{H}/vitals", single("height", 170, "cm"), "observation")
        assert one.put("/api/v1/me/profile", {"display_name": "Synthetic One", "allergies": "synthetic-dust"}).status_code == 200
        two, uid2 = _person(source, "withdraws@example.test")
        _one_of_each(two, uid2)

    bundle = backup.create_backup(url, str(files), str(tmp_path / "b"))

    for path, number in {**gone, f"{H}/vitals/": weight}.items():
        r = one.delete(f"{path.rstrip('/')}/{number}")
        assert r.status_code == 200, (path, r.get_json())
    assert one.delete("/api/v1/me/profile").status_code == 200
    for purpose in ("health_tracking", "lab_report_processing"):
        assert two.post(f"/api/v1/me/consents/{purpose}/withdraw", {}).status_code == 200
    text = (files / ledger.LEDGER_NAME).read_text()
    assert "@example" not in text and "ynthetic" not in text                  # numbers only

    url2, files2 = new_db() if new_db else f"sqlite:///{tmp_path / 'restored.db'}", tmp_path / "restored"
    assert backup.restore_backup(str(bundle), url2, str(files2), erasure_ledger=str(files / ledger.LEDGER_NAME))["status"] == "ok"
    restored = make_app(DATABASE_URL=url2, LAB_STORAGE_DIR=str(files2))
    with restored.app_context():
        with independent_session() as s:                                      # the backup brought everything back
            assert all(_there(s, p, n) for p, n in gone.items()) and s.get(UserProfile, uid) is not None
            assert s.scalar(select(HealthCalculation).where(HealthCalculation.user_id == uid)) is not None
        out = maintenance.run()
        assert out["failed"] == [] and out["counts"][WITHDRAWN] == 2
        assert out["counts"][ITEMS] == len(gone) + 2                          # and the weight, and the profile
        with independent_session() as s:
            assert not any(_there(s, p, n) for p, n in gone.items())
            assert all(_there(s, p, n) for p, n in kept.items())              # nothing else was touched
            assert s.get(UserProfile, uid) is None and s.get(HealthObservation, weight) is None
            assert s.scalar(select(HealthCalculation).where(HealthCalculation.user_id == uid)) is None    # computed from it
            assert not s.scalars(select(LabObservation).where(LabObservation.report_id == gone["/api/v1/labs/reports"])).all()
            status = {c.purpose: c.status for c in s.scalars(select(ConsentRecord).where(ConsentRecord.user_id == uid2))}
            assert status == {"health_data_storage": "granted", "lab_report_processing": "withdrawn",
                              "health_tracking": "withdrawn", "medical_history_storage": "granted", "care_planning": "granted"}
            for model in (LabReport, LabObservation, HealthObservation, HealthGoal, HealthLifestyleRecord):
                assert s.scalar(select(model).where(model.user_id == uid2)) is None, model
            assert s.scalar(select(HealthHistoryEntry).where(HealthHistoryEntry.user_id == uid2)) is not None
        assert len([p for p in files2.iterdir() if len(p.name) == 32]) == 1   # only the report that was kept
        again = maintenance.run()
        assert again["failed"] == [] and again["counts"][WITHDRAWN] == again["counts"][ITEMS] == 0


def test_a_profile_or_consent_given_again_is_not_taken_away(app, api):
    """Maintenance runs every hour, also without a restore."""
    consented(api)
    assert api.put("/api/v1/me/profile", {"display_name": "First"}).status_code == 200
    assert api.delete("/api/v1/me/profile").status_code == 200
    assert api.put("/api/v1/me/profile", {"display_name": "Second"}).status_code == 200
    assert api.post("/api/v1/me/consents/lab_report_processing/withdraw", {}).status_code == 200
    assert api.grant("lab_report_processing").status_code == 201
    rid, _ = confirm_report(api)
    with app.app_context():
        out = maintenance.run()
        assert out["failed"] == [] and out["counts"][WITHDRAWN] == out["counts"][ITEMS] == 0
    assert api.get("/api/v1/me/profile").get_json()["profile"]["display_name"] == "Second"
    assert api.get(f"/api/v1/labs/reports/{rid}").status_code == 200


def test_a_consent_replaced_by_a_new_notice_is_withdrawn_in_the_backup_too(app, api):
    """The backup holds the first version as granted. The person accepted a second one later and then withdrew."""
    uid = consented(api)["id"]
    with app.app_context():
        with independent_session() as s:
            row = s.scalar(select(ConsentRecord).where(ConsentRecord.user_id == uid,
                                                       ConsentRecord.purpose == "lab_report_processing"))
            row.notice_version, first = "synthetic-older-notice", row.id
        assert api.grant("lab_report_processing").status_code == 201
        assert api.post("/api/v1/me/consents/lab_report_processing/withdraw", {}).status_code == 200
        with independent_session() as s:                    # what the restore brings back
            for row in s.scalars(select(ConsentRecord).where(ConsentRecord.user_id == uid,
                                                             ConsentRecord.purpose == "lab_report_processing")):
                if row.id == first:
                    row.status, row.withdrawn_at, row.withdrawal_reason = "granted", None, None
                else:
                    s.delete(row)
        assert maintenance.run()["counts"][WITHDRAWN] == 1
        with independent_session() as s:
            assert s.get(ConsentRecord, first).status == "withdrawn"


def test_leaving_the_pilot_is_kept(app, api):
    uid = api.register()["id"]
    with app.app_context():
        from preventvital.pilot import service
        with independent_session() as s:
            row = PilotParticipant(study_number="SYN-0001", user_id=uid, criteria_version="x", consent_version="x")
            s.add(row)
            s.flush()
            service.end(s, row, "withdrawn", "participant")
        with independent_session() as s:
            s.get(PilotParticipant, "SYN-0001").status = "enrolled"
        assert maintenance.run()["counts"][WITHDRAWN] == 1
        with independent_session() as s:
            assert s.get(PilotParticipant, "SYN-0001").status == "withdrawn"


def test_a_deletion_that_was_undone_is_not_recorded(app, api):
    api.register()
    with app.app_context():
        s = app.extensions["preventvital"].db.session_factory()
        s.execute(select(1))
        ledger.record_after_commit(s, "goal", ["a" * 32])
        s.rollback()
        s.execute(select(1))
        ledger.record_after_commit(s, "goal", ["b" * 32])
        s.commit()
        s.execute(select(1))
        s.commit()
        s.close()
        assert ledger.ids("goal") == ["b" * 32]
        assert ledger.path().read_text().count("goal:") == 1                  # once, also after the next commit


def test_every_way_to_delete_is_on_the_list(app):
    """A new DELETE route must be decided here: recorded for a restore, or no data of a person."""
    recorded = {"/api/v1/me/profile", "/api/v1/vita/conversations", "/api/v1/vita/conversations/<conv_id>",
                *(f"{p}/<{name}>" for p, name in zip(MODELS, ("report_id", "obs_id", "obj_id", "goal_id", "obj_id", "obj_id",
                                                              "item_id", "enrollment_id"), strict=True))}
    not_of_a_person = {"/api/v1/admin/users/<user_id>/roles/<role_name>", "/api/v1/admin/knowledge/documents/<path:doc_key>"}
    found = {r.rule for r in app.url_map.iter_rules() if "DELETE" in (r.methods or ()) and r.rule.startswith("/api/v1")}
    assert found == recorded | not_of_a_person
    assert set(ledger.KINDS) - {"account", "chat", "vita"} == set(ledger._again)


def test_the_restore_keeps_every_kind_of_line():
    import re
    number = "0123456789abcdef" * 2
    lines = [number, *(f"{k}:{number}" for k in ledger.KINDS[1:]), f"profile:{number}@1798000000000000"]
    assert re.findall(ledger_copy.LINE, "\n".join([*lines, "somebody@example.test", "goal:short"]), re.M) == lines
