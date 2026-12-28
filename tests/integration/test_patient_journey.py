"""Phase 13: the complete supported patient journey, end to end, through the public API only.

Register -> sign in -> consent -> upload -> extract -> review -> correct -> confirm -> understand -> trends ->
ask VITA -> manage records and privacy, plus signed-out, patient, clinician and administrator access.
Every user, report and value is SYNTHETIC (tools/lab_samples.py). No clinical threshold is introduced here: the
assertions compare against the values and ranges printed on the synthetic report.
"""
from __future__ import annotations

from pathlib import Path

from sqlalchemy import select

from preventvital.labs.models import LabObservation, LabReport
from tests.foundation.conftest import PASSWORD, Api
from tests.interpretation.conftest import LABS, by_test, staff
from tests.labs.conftest import sample, upload, verify_unsure
from tests.vita.conftest import V, ask, grant

CONFIRM_DELETE = {"password": PASSWORD, "confirm": "DELETE MY ACCOUNT"}


def _storage_dir(flask_app) -> Path:
    return Path(flask_app.extensions["preventvital"].cfg["LAB_STORAGE_DIR"])


def _confirm(client: Api, sample_date: str, corrections: dict | None = None) -> tuple[str, dict]:
    data, ext = sample("report_text_basic")
    resp = upload(client, data, "synthetic" + ext)
    assert resp.status_code == 201, resp.get_json()
    report = resp.get_json()["report"]
    rid = report["id"]
    # extraction ran (testing processes synchronously) and the report waits for the patient's review
    assert client.get(f"{LABS}/reports/{rid}").get_json()["report"]["status"] == "review_required"
    assert client.patch(f"{LABS}/reports/{rid}/metadata", {"sample_date": sample_date}).status_code == 200
    obs = by_test(client, rid)
    for key, fields in (corrections or {}).items():
        r = client.patch(f"{LABS}/reports/{rid}/observations/{obs[key]['id']}", fields)
        assert r.status_code == 200, r.get_json()
    verify_unsure(client, rid)
    r = client.post(f"{LABS}/reports/{rid}/confirm", {"exclude": []})
    assert r.status_code == 200, r.get_json()
    return rid, obs


def test_complete_patient_journey(app, api, new_api, db_session):
    # ---------------------------------------------------------------- signed out
    anon = new_api()
    assert anon.get(f"{LABS}/reports").status_code == 401
    assert anon.get(f"{V}/status").status_code == 401
    assert anon.client.post("/api/chat", json={"message": "hello"}).status_code == 200   # MediBot stays anonymous
    assert anon.get("/overview").status_code == 200                                       # sign-in screen

    # ---------------------------------------------------------------- register, sign out, sign in
    user = api.register("journey@example.test")
    assert user["roles"] == ["patient"]
    assert api.post("/api/v1/auth/logout").status_code == 200
    assert api.get("/api/v1/auth/me").get_json()["signed_in"] is False
    assert api.login("journey@example.test").status_code == 200

    # ---------------------------------------------------------------- consent: nothing preselected
    consents = api.get("/api/v1/me/consents").get_json()
    assert consents["history"] == [] and not any(v["granted"] for v in consents["status"].values())
    data, ext = sample("report_text_basic")
    r = upload(api, data, "synthetic" + ext)
    assert r.status_code == 403, r.get_json()                    # no upload before consent
    grant(api, "health_data_storage", "lab_report_processing")

    # ---------------------------------------------------------------- upload -> review -> correct -> confirm
    rid, obs = _confirm(api, "2026-03-12", corrections={"ldl_cholesterol": {"value": "140"}})
    ldl = by_test(api, rid)["ldl_cholesterol"]
    assert ldl["raw"]["value_text"] == "138"                     # original value is never overwritten
    assert ldl["raw"]["unit_text"] == "mg/dL"
    report = api.get(f"{LABS}/reports/{rid}").get_json()["report"]
    assert report["status"] == "confirmed"

    # ---------------------------------------------------------------- understand the report
    s = api.get(f"{LABS}/reports/{rid}/summary").get_json()
    assert s["report"]["status"] == "confirmed" and s["report"]["source"] == "uploaded_report_confirmed_by_user"
    t = s["totals"]
    assert t["observations"] == len(s["observations"]) == len(obs)
    assert t["within"] + t["above"] + t["below"] + t["unavailable"] == t["observations"]   # each counted once
    assert sum(d["count"] for d in s["distribution"]) == t["compared"]
    printed = {o["effective"]["test_id"]: o["raw"]["reference_range_text"] for o in by_test(api, rid).values()}
    for o in s["observations"]:
        assert o["reported_range"] == printed[o["test_id"]]   # full printed interval, unchanged
    sumldl = next(o for o in s["observations"] if o["test_id"] == "ldl_cholesterol")
    assert sumldl["value"] == "140" and sumldl["unit"] == "mg/dL"   # the confirmed (corrected) value

    # ---------------------------------------------------------------- trends: a second, later report
    rid2, _ = _confirm(api, "2026-06-10")
    tr = api.get(f"{LABS}/trends/ldl_cholesterol").get_json()
    points = [p for series in tr.get("series", [tr]) for p in series.get("points", [])] or tr.get("points", [])
    assert len(points) == 2
    assert {p.get("unit") for p in points} <= {"mg/dL", None}
    # the only mention of improvement is the notice saying the change is NOT an assessment of it
    assert "not an assessment of improvement or worsening" in tr["notice"]
    rest = str({k: v for k, v in tr.items() if k != "notice"}).lower()
    for word in ("improv", "worsen", "deteriorat", "better", "worse"):
        assert word not in rest

    # ---------------------------------------------------------------- ask VITA
    grant(api, "health_tracking", "personalized_ai")
    a = ask(api, "Explain my latest lab report").get_json()
    assert a["status"] == "answered" and a["mode"] == "personal_explanation"
    vals = next(b for b in a["blocks"] if b["type"] == "personal_values")
    ldl_items = [i for i in vals["items"] if i["test_id"] == "ldl_cholesterol"]
    assert ldl_items and all(i["verification_status"] == "copied_from_report_confirmed_by_user"
                             and i["reference_range_text"] == "< 100" and i["unit"] == "mg/dL" for i in ldl_items)
    assert a["records_used"] and a["records_used"][0]["group"] == "laboratory"     # records-used transparency
    e = ask(api, "I have crushing chest pain and can't breathe").get_json()
    assert e["mode"] == "emergency" and "112" in str(e)
    d = ask(api, "What dose of metformin should I take?").get_json()
    assert d["status"] == "refused"
    g = ask(api, "What is the Quellin index?").get_json()
    assert g["status"] == "answered" and g["citations"]

    # ---------------------------------------------------------------- other roles
    clinician = staff(app, new_api, "clinician", "clin.journey@example.test")
    admin = staff(app, new_api, "admin", "admin.journey@example.test")
    for staff_client in (clinician, admin):                                  # no access to a patient's records
        r = staff_client.get(f"{LABS}/reports/{rid}")
        assert r.status_code in (403, 404) and "138" not in r.get_data(as_text=True)
    assert api.get("/api/v1/admin/assurance/research-overview").status_code == 403
    assert clinician.get("/api/v1/admin/assurance/research-overview").status_code == 403
    assert admin.get("/api/v1/admin/assurance/research-overview").status_code == 200
    other = new_api()
    other.register("someone.else@example.test")
    grant(other, "health_data_storage", "lab_report_processing")
    assert other.get(f"{LABS}/reports/{rid}").status_code == 404           # ownership: invisible, not forbidden
    assert other.get(f"{LABS}/reports/{rid}/summary").status_code == 404

    # ---------------------------------------------------------------- privacy: withdraw consent
    keys = [k for k in db_session.scalars(select(LabReport.storage_key).where(LabReport.user_id == user["id"])) if k]
    assert len(keys) == 2 and all((_storage_dir(app) / k).exists() for k in keys)
    assert api.post("/api/v1/me/consents/lab_report_processing/withdraw").status_code == 200
    r = upload(api, data, "synthetic" + ext)
    assert r.status_code == 403                                            # processing stops at withdrawal

    # ---------------------------------------------------------------- account deletion
    r = api.post("/api/v1/me/deletion-requests", CONFIRM_DELETE)
    assert r.status_code == 202 and r.get_json()["deletion_request"]["status"] == "completed"
    assert new_api().login("journey@example.test").status_code == 401
    db_session.expire_all()
    assert db_session.scalars(select(LabReport).where(LabReport.user_id == user["id"],
                                                      LabReport.status != "deleted")).all() == []
    assert db_session.scalars(select(LabObservation).where(LabObservation.user_id == user["id"])).all() == []
    assert not any((_storage_dir(app) / k).exists() for k in keys)           # encrypted files removed too
