"""Lab API: auth, consent, upload safety, ownership, corrections, confirmation, deletion, privacy."""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path

import pymupdf
from sqlalchemy import select, text

from preventvital.labs.models import LabExtractionJob, LabObservation, LabReport, LabRevision
from preventvital.models import AuditEvent

from .conftest import cfg, consented, needs_ocr, sample, upload, verify_unsure

BASE = "/api/v1/labs"


def _obs(api, rid):
    resp = api.get(f"{BASE}/reports/{rid}/observations")
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["observations"]


def _by_name(observations):
    return {o["raw"]["printed_name"]: o for o in observations}


def _files(app):
    d = Path(cfg(app)["LAB_STORAGE_DIR"])
    return sorted(p.name for p in d.iterdir() if not p.name.startswith(".")) if d.exists() else []


def _audit(app, action):
    with app.extensions["preventvital"].db.session_factory() as s:
        return list(s.scalars(select(AuditEvent).where(AuditEvent.action == action)))


# ------------------------------------------------------------ access control
def test_endpoints_require_login(api):
    for method, path in [("get", "/reports"), ("get", "/reports/x"), ("get", "/observations"),
                         ("get", "/catalogue"), ("delete", "/reports/x"), ("post", "/reports/x/confirm")]:
        resp = getattr(api, method)(BASE + path)
        assert resp.status_code == 401, (method, path)
    data, _ = sample("report_text_basic")
    assert upload(api, data).status_code == 401


def test_upload_and_reads_require_both_consents(api, app):
    api.register()
    data, _ = sample("report_text_basic")
    resp = upload(api, data)
    assert resp.status_code == 403
    assert set(resp.get_json()["missing_consents"]) == {"health_data_storage", "lab_report_processing"}
    api.grant("health_data_storage")
    resp = upload(api, data)
    assert resp.status_code == 403 and resp.get_json()["missing_consents"] == ["lab_report_processing"]
    assert api.get(BASE + "/reports").status_code == 403
    assert api.get(BASE + "/observations").status_code == 403
    assert _audit(app, "lab.consent_missing")
    assert _files(app) == []                                   # nothing was stored


def test_consent_is_not_preselected_and_lab_notice_is_current(api):
    api.register()
    status = api.get("/api/v1/me/consents").get_json()["status"]
    assert not status["lab_report_processing"]["granted"] and not status["health_data_storage"]["granted"]
    purposes = {p["purpose"]: p for p in api.get("/api/v1/consents/purposes").get_json()["purposes"]}
    lab = purposes["lab_report_processing"]
    assert lab["notice_version"] == "0.2-draft" and "not available yet" not in lab["notice"]
    assert "not sent to outside AI services" in lab["notice"]


def test_labs_disabled_without_storage(make_app):
    from tests.foundation.conftest import Api
    app = make_app(LAB_STORAGE_DIR=None)
    api = Api(app)
    consented(api)
    data, _ = sample("report_text_basic")
    assert upload(api, data).status_code == 503
    assert api.get(BASE + "/reports").status_code == 503


# ---------------------------------------------------------------- upload flow
def test_text_pdf_upload_extracts_for_review(uploaded, app):
    api, report = uploaded
    assert report["status"] == "review_required"
    assert report["content_type"] == "application/pdf" and report["original_filename"] == "synthetic.pdf"
    assert report["observation_count"] == 6 and report["sample_date"] == "2026-03-12"
    assert report["metadata"]["extracted"]["patient_name"] == "Asha Verma"
    assert {w["code"] for w in report["warnings"]} == {"sample_date_day_first_assumed"}
    obs = _by_name(_obs(api, report["id"]))
    h = obs["HbA1c"]
    assert h["raw"]["value_text"] == "6.1" and h["effective"]["test_id"] == "hba1c"
    assert h["effective"]["printed_flag"] == "high" and h["status"] == "pending" and h["source_page"] == 1
    listed = api.get(BASE + "/reports").get_json()["reports"]
    assert [r["id"] for r in listed] == [report["id"]]
    assert api.get(f"{BASE}/reports/{report['id']}/status").get_json()["status"] == "review_required"
    with app.extensions["preventvital"].db.session_factory() as s:
        job = s.scalar(select(LabExtractionJob).where(LabExtractionJob.report_id == report["id"]))
        assert job.status == "succeeded" and job.stats["observations"] == 6


@needs_ocr
def test_image_upload_is_ocrd(lab_api):
    data, ext = sample("report_image_png")
    resp = upload(lab_api, data, "photo" + ext)
    assert resp.status_code == 201
    report = resp.get_json()["report"]
    assert report["status"] == "review_required" and report["stats"]["ocr_pages"] == 1
    assert "Haemoglobin" in _by_name(_obs(lab_api, report["id"]))


def test_original_file_can_be_compared(uploaded):
    api, report = uploaded
    resp = api.get(f"{BASE}/reports/{report['id']}/file")
    assert resp.status_code == 200 and resp.mimetype == "application/pdf"
    assert resp.data == sample("report_text_basic")[0]
    assert resp.headers["Cache-Control"] == "no-store" and "sandbox" in resp.headers["Content-Security-Policy"]
    assert resp.headers["Content-Disposition"].startswith("attachment")     # PDFs are never rendered in-origin


def test_upload_rejections(lab_api, make_app):
    png = sample("report_image_png")[0]
    assert upload(lab_api, b"plain text, not a report", "r.txt").status_code == 415
    assert upload(lab_api, png, "r.pdf").get_json()["code"] == "type_mismatch"
    assert upload(lab_api, b"%PDF-1.4 broken" * 10, "r.pdf").get_json()["code"] == "corrupt_file"
    assert upload(lab_api, b"", "r.pdf").get_json()["code"] == "empty_file"
    assert upload(lab_api, png, "r.png", field="other").get_json()["code"] == "one_file_required"
    resp = lab_api.client.post(BASE + "/reports", data={"file": [(__import__("io").BytesIO(png), "a.png"),
                                                                 (__import__("io").BytesIO(png), "b.png")]},
                               headers={"X-CSRF-Token": lab_api.csrf}, content_type="multipart/form-data")
    assert resp.get_json()["code"] == "one_file_required"
    assert lab_api.get(BASE + "/reports").get_json()["reports"] == []


def test_oversized_upload_is_rejected(make_app):
    from tests.foundation.conftest import Api
    app = make_app(LAB_MAX_UPLOAD_BYTES=5000)
    api = Api(app)
    consented(api)
    resp = upload(api, sample("report_image_png")[0], "big.png")
    assert resp.status_code == 413 and resp.get_json()["code"] == "file_too_large"
    assert _files(app) == []


def test_upload_needs_csrf(lab_api):
    import io
    resp = lab_api.client.post(BASE + "/reports", data={"file": (io.BytesIO(b"%PDF-"), "a.pdf")},
                               content_type="multipart/form-data")
    assert resp.status_code == 403


def test_upload_rate_limit(make_app):
    from tests.foundation.conftest import Api
    app = make_app(RATE_LIMITS={"lab_upload": (2, 3600)})
    api = Api(app)
    consented(api)
    for _ in range(2):
        upload(api, b"not a report", "a.txt")
    assert upload(api, b"not a report", "a.txt").status_code == 429


def test_unreadable_report_is_marked_failed(lab_api):
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 80), "Synthetic cover letter without any laboratory results on it.")
    resp = upload(lab_api, doc.tobytes(), "letter.pdf")
    assert resp.status_code == 201
    report = resp.get_json()["report"]
    assert report["status"] == "failed" and report["error_code"] == "not_a_lab_report"   # Phase 21: more specific
    assert report["error_message"]
    rid = report["id"]
    assert lab_api.post(f"{BASE}/reports/{rid}/confirm", {}).status_code == 409
    assert lab_api.delete(f"{BASE}/reports/{rid}").status_code == 200


def test_duplicate_upload_notice(lab_api):
    data, _ = sample("report_text_basic")
    assert upload(lab_api, data).get_json()["notices"] == []
    assert upload(lab_api, data).get_json()["notices"] == ["duplicate_upload"]


# -------------------------------------------------------------- encryption
def test_files_and_sensitive_columns_are_encrypted(uploaded, app):
    api, report = uploaded
    names = _files(app)
    assert len(names) == 1 and "synthetic" not in names[0]
    blob = (Path(cfg(app)["LAB_STORAGE_DIR"]) / names[0]).read_bytes()
    assert blob.startswith(b"pv1:") and b"Asha" not in blob and b"%PDF" not in blob
    with app.extensions["preventvital"].db.engine.connect() as conn:
        row = conn.execute(text("SELECT original_filename, metadata_raw FROM lab_reports")).one()
        assert all(v.startswith("pv1:") for v in row)
        for raw, normalized in conn.execute(text("SELECT raw, normalized FROM lab_observations")):
            assert raw.startswith("pv1:") and normalized.startswith("pv1:")
        dump = " ".join(str(v) for r in conn.execute(text("SELECT * FROM lab_observations")) for v in r)
        assert "HbA1c" not in dump and "hba1c" not in dump and "Asha" not in dump


def test_no_report_content_in_logs_or_audit(lab_api, app, caplog):
    caplog.set_level(logging.DEBUG)
    data, _ = sample("report_text_basic")
    rid = upload(lab_api, data, "Asha-Verma-results.pdf").get_json()["report"]["id"]
    _obs(lab_api, rid)
    for secret in ("Asha", "Verma", "HbA1c", "Sunrise"):
        assert secret not in caplog.text
    with app.extensions["preventvital"].db.session_factory() as s:
        events = s.scalars(select(AuditEvent).where(AuditEvent.action.like("lab.%"))).all()
    assert {"lab.report.upload", "lab.report.process", "lab.observations.read"} <= {e.action for e in events}
    blob = json.dumps([e.details for e in events])
    assert "Asha" not in blob and "HbA1c" not in blob and "6.1" not in blob


# ---------------------------------------------------------------- ownership
def test_cross_user_access_fails_and_is_audited(uploaded, new_api, app):
    owner, report = uploaded
    rid = report["id"]
    oid = _obs(owner, rid)[0]["id"]
    other = new_api()
    consented(other)
    paths = [("get", f"/reports/{rid}"), ("get", f"/reports/{rid}/file"), ("get", f"/reports/{rid}/observations"),
             ("get", f"/reports/{rid}/status"), ("get", f"/reports/{rid}/revisions"),
             ("post", f"/reports/{rid}/confirm"), ("delete", f"/reports/{rid}")]
    for method, path in paths:
        resp = getattr(other, method)(BASE + path)
        assert resp.status_code == 404, (method, path)
    assert other.patch(f"{BASE}/reports/{rid}/observations/{oid}", {"value": "9"}).status_code == 404
    assert other.patch(f"{BASE}/reports/{rid}/metadata", {"lab_name": "x"}).status_code == 404
    assert other.get(BASE + "/reports").get_json()["reports"] == []
    assert len(_audit(app, "authz.cross_user_denied")) >= len(paths)
    # Owner's data untouched.
    assert owner.get(f"{BASE}/reports/{rid}").get_json()["report"]["status"] == "review_required"


def test_observation_must_belong_to_report(lab_api):
    data, _ = sample("report_text_basic")
    r1 = upload(lab_api, data).get_json()["report"]["id"]
    r2 = upload(lab_api, sample("report_table_lft")[0]).get_json()["report"]["id"]
    foreign = _obs(lab_api, r2)[0]["id"]
    assert lab_api.patch(f"{BASE}/reports/{r1}/observations/{foreign}", {"value": "1"}).status_code == 404


# -------------------------------------------------------------- corrections
def test_correction_keeps_original_and_records_history(uploaded, app):
    api, report = uploaded
    rid = report["id"]
    h = _by_name(_obs(api, rid))["HbA1c"]
    resp = api.patch(f"{BASE}/reports/{rid}/observations/{h['id']}", {"value": "6.2", "reason": "typo check"})
    assert resp.status_code == 200, resp.get_json()
    o = resp.get_json()["observation"]
    assert o["raw"]["value_text"] == "6.1"                     # original never overwritten
    assert o["corrections"] == {"value": "6.2"} and o["effective"]["value"] == "6.2"
    resp = api.patch(f"{BASE}/reports/{rid}/observations/{h['id']}", {"unit": "mmol/mol"})
    assert resp.get_json()["observation"]["effective"]["canonical_unit"] == "%"
    revs = api.get(f"{BASE}/reports/{rid}/revisions").get_json()["revisions"]
    assert [r["changes"] for r in revs] == [{"value": {"from": "6.1", "to": "6.2"}},
                                            {"unit": {"from": "%", "to": "mmol/mol"}}]
    assert revs[0]["reason"] == "typo check"
    with app.extensions["preventvital"].db.engine.connect() as conn:
        assert all(c.startswith("pv1:") for (c,) in conn.execute(text("SELECT changes FROM lab_revisions")))


def test_correct_test_mapping_and_mark_unmapped(lab_api):
    rid = upload(lab_api, sample("report_table_lft")[0]).get_json()["report"]["id"]
    obs = _by_name(_obs(lab_api, rid))
    ferritin = obs["Ferritin"]
    resp = lab_api.patch(f"{BASE}/reports/{rid}/observations/{ferritin['id']}", {"test_id": "hemoglobin"})
    eff = resp.get_json()["observation"]["effective"]
    assert eff["test_id"] == "hemoglobin" and eff["mapping_method"] == "user"
    alt = obs["SGPT (ALT)"]
    resp = lab_api.patch(f"{BASE}/reports/{rid}/observations/{alt['id']}", {"test_id": None})
    assert resp.get_json()["observation"]["effective"]["test_id"] is None


def test_invalid_corrections(uploaded):
    api, report = uploaded
    rid = report["id"]
    oid = _obs(api, rid)[0]["id"]
    url = f"{BASE}/reports/{rid}/observations/{oid}"
    assert api.patch(url, {"value": 6.2}).get_json()["code"] == "invalid_field"           # must be text
    assert api.patch(url, {"test_id": "unobtainium"}).get_json()["code"] == "unknown_test"
    assert api.patch(url, {"is_normal": True}).get_json()["code"] == "unknown_fields"
    assert api.patch(url, {}).get_json()["code"] == "no_changes"
    assert api.patch(url, {"printed_name": " "}).status_code == 400
    meta = f"{BASE}/reports/{rid}/metadata"
    assert api.patch(meta, {"sample_date": "12/03/2026"}).status_code == 400
    assert api.patch(meta, {"sample_date": "2999-01-01"}).status_code == 400


def test_corrected_invalid_value_clears_blocking_warning(lab_api):
    rid = upload(lab_api, sample("report_edge_cases")[0]).get_json()["report"]["id"]
    tsh = next(o for o in _obs(lab_api, rid) if o["effective"]["test_id"] == "tsh")
    resp = lab_api.patch(f"{BASE}/reports/{rid}/observations/{tsh['id']}", {"value": "abc"})
    assert "invalid_number" in resp.get_json()["observation"]["blocking_warnings"]
    resp = lab_api.patch(f"{BASE}/reports/{rid}/observations/{tsh['id']}", {"value": "1.85"})
    codes = [w["code"] for w in resp.get_json()["observation"]["warnings"]]
    assert "invalid_number" not in codes and "ambiguous_decimal" not in codes and "low_confidence" not in codes


# ------------------------------------------------------------- confirmation
def test_confirmation_requires_sample_date_and_resolved_warnings(lab_api):
    rid = upload(lab_api, sample("report_edge_cases")[0]).get_json()["report"]["id"]
    resp = lab_api.post(f"{BASE}/reports/{rid}/confirm", {})
    # audit package 3: "Glucose 1,234" (no unit, no range) is on this page and was dropped without a sign before
    assert resp.status_code == 409 and resp.get_json()["report"] == ["missing_sample_date", "unread_lines"]
    unread = lab_api.get(f"{BASE}/reports/{rid}").get_json()["report"]["unread_lines"]
    assert [ln["text"] for ln in unread["lines"]] == ["Glucose  1,234"] and unread["open"] == 1
    assert lab_api.post(f"{BASE}/reports/{rid}/unread-lines", {"all": True}).status_code == 200
    assert lab_api.get(BASE + "/observations").get_json()["observations"] == []
    assert lab_api.patch(f"{BASE}/reports/{rid}/metadata", {"sample_date": "2026-02-02"}).status_code == 200
    obs = _obs(lab_api, rid)
    tsh = next(o for o in obs if o["effective"]["test_id"] == "tsh")
    lab_api.patch(f"{BASE}/reports/{rid}/observations/{tsh['id']}", {"value": "not a number"})
    resp = lab_api.post(f"{BASE}/reports/{rid}/confirm", {})
    assert resp.status_code == 409 and tsh["id"] in resp.get_json()["observations"]
    assert all(o["status"] == "pending" for o in _obs(lab_api, rid))       # nothing half-confirmed
    verify_unsure(lab_api, rid, [tsh["id"]])
    resp = lab_api.post(f"{BASE}/reports/{rid}/confirm", {"exclude": [tsh["id"]]})
    assert resp.status_code == 200, resp.get_json()
    statuses = {o["id"]: o["status"] for o in resp.get_json()["observations"]}
    assert statuses[tsh["id"]] == "rejected" and list(statuses.values()).count("confirmed") == len(obs) - 1


def test_confirmed_history_and_locking(uploaded):
    api, report = uploaded
    rid = report["id"]
    obs = _obs(api, rid)
    excluded = _by_name(obs)["Triglycerides"]["id"]
    assert api.patch(f"{BASE}/reports/{rid}/metadata", {"sample_date": "2026-03-12"}).status_code == 200
    verify_unsure(api, rid, [excluded])
    resp = api.post(f"{BASE}/reports/{rid}/confirm", {"exclude": [excluded]})
    assert resp.status_code == 200 and resp.get_json()["report"]["status"] == "confirmed"
    history = api.get(BASE + "/observations").get_json()["observations"]
    assert len(history) == 5 and all(h["sample_date"] == "2026-03-12" for h in history)
    hba1c = next(h for h in history if h["test_id"] == "hba1c")
    assert hba1c["value"] == "6.1" and hba1c["scorable"] is True and hba1c["printed_flag"] == "high"
    assert "Triglycerides" not in {h["test_name"] for h in history}
    only = api.get(BASE + "/observations?test_id=hba1c").get_json()["observations"]
    assert [h["test_id"] for h in only] == ["hba1c"]
    assert api.get(BASE + "/observations?test_id=nope").status_code == 400
    # Confirmed reports are locked.
    assert api.patch(f"{BASE}/reports/{rid}/observations/{obs[0]['id']}", {"value": "1"}).status_code == 409
    assert api.patch(f"{BASE}/reports/{rid}/metadata", {"lab_name": "x"}).status_code == 409
    assert api.post(f"{BASE}/reports/{rid}/confirm", {}).status_code == 409


def test_unconfirmed_results_are_never_in_history(uploaded):
    api, _ = uploaded
    assert api.get(BASE + "/observations").get_json()["observations"] == []


def test_confirm_rejects_foreign_or_bad_exclusions(uploaded):
    api, report = uploaded
    url = f"{BASE}/reports/{report['id']}/confirm"
    assert api.post(url, {"exclude": ["f" * 32]}).get_json()["code"] == "unknown_observation"
    assert api.post(url, {"exclude": "all"}).status_code == 400
    assert api.post(url, {"exclude": [], "force": True}).status_code == 400
    everything = [o["id"] for o in _obs(api, report["id"])]
    assert api.post(url, {"exclude": everything}).get_json()["code"] == "nothing_to_confirm"


# ----------------------------------------------------------------- deletion
def test_user_delete_removes_file_and_results(uploaded, app):
    api, report = uploaded
    rid = report["id"]
    api.patch(f"{BASE}/reports/{rid}/metadata", {"sample_date": "2026-03-12"})
    verify_unsure(api, rid)
    assert api.post(f"{BASE}/reports/{rid}/confirm", {}).status_code == 200
    assert _files(app)
    assert api.delete(f"{BASE}/reports/{rid}").status_code == 200
    assert _files(app) == []
    assert api.get(f"{BASE}/reports/{rid}").status_code == 404
    assert api.get(BASE + "/observations").get_json()["observations"] == []
    assert api.get(BASE + "/reports").get_json()["reports"] == []
    with app.extensions["preventvital"].db.session_factory() as s:
        tomb = s.get(LabReport, rid)
        assert tomb.status == "deleted" and tomb.original_filename is None and tomb.metadata_raw is None
        assert tomb.storage_key is None
        assert s.scalars(select(LabObservation).where(LabObservation.report_id == rid)).all() == []
        assert s.scalars(select(LabRevision).where(LabRevision.report_id == rid)).all() == []
    assert _audit(app, "lab.report.delete")


def test_delete_works_without_consent(uploaded, app):
    api, report = uploaded
    with app.extensions["preventvital"].db.session_factory() as s:   # simulate a lapsed consent record
        s.execute(text("UPDATE consent_records SET status='superseded' WHERE purpose='lab_report_processing'"))
        s.commit()
    assert api.get(BASE + "/reports").status_code == 403
    assert api.delete(f"{BASE}/reports/{report['id']}").status_code == 200
    assert _files(app) == []


def test_withdrawing_lab_consent_erases_lab_data(uploaded, app):
    api, _ = uploaded
    resp = api.post("/api/v1/me/consents/lab_report_processing/withdraw", {})
    assert resp.status_code == 200, resp.get_json()
    erased = resp.get_json()["erased"]
    assert erased["lab_reports"] == 1 and erased["lab_files"] == 1
    assert _files(app) == []
    with app.extensions["preventvital"].db.session_factory() as s:
        assert s.scalars(select(LabReport)).all() == [] and s.scalars(select(LabObservation)).all() == []


def test_withdrawing_health_storage_also_erases_lab_data(uploaded, app):
    api, _ = uploaded
    resp = api.post("/api/v1/me/consents/health_data_storage/withdraw", {})
    assert resp.status_code == 200
    assert "lab_report_processing" in resp.get_json()["withdrawn_purposes"]
    assert _files(app) == []


def test_account_erasure_removes_lab_data(uploaded, app):
    from preventvital.models import User
    from preventvital.privacy import erasure
    api, report = uploaded
    with app.app_context():
        ext = app.extensions["preventvital"]
        with ext.db.session_factory() as s:
            user = s.scalar(select(User))
            summary = erasure.erase_account(s, user)
            s.commit()
    assert summary["lab_reports"] == 1
    assert _files(app) == []
    with app.extensions["preventvital"].db.session_factory() as s:
        assert s.scalars(select(LabReport)).all() == []


# ------------------------------------------------------------ operations
def test_deferred_processing_via_cli(make_app):
    from tests.foundation.conftest import Api
    app = make_app(LAB_PROCESS_INLINE=False)
    api = Api(app)
    consented(api)
    rid = upload(api, sample("report_text_basic")[0]).get_json()["report"]["id"]
    assert api.get(f"{BASE}/reports/{rid}/status").get_json()["status"] == "uploaded"
    out = app.test_cli_runner().invoke(args=["preventvital", "process-lab-reports"]).output
    assert "Processed 1 lab report" in out
    assert api.get(f"{BASE}/reports/{rid}/status").get_json()["status"] == "review_required"


def test_key_rotation_covers_lab_rows_and_files(uploaded, app):
    from preventvital.cli import rotate_lab_encryption
    from preventvital.core import crypto
    api, report = uploaded
    old = "testing-only-key-never-use-for-real-data-0000"
    new = "synthetic-rotation-key-material-2222222222222"
    crypto.set_keyring(crypto.KeyRing([new, old]))
    try:
        with app.app_context():
            counts = rotate_lab_encryption()
        assert counts["files"] == 1 and counts["rows"] >= 7
        crypto.set_keyring(crypto.KeyRing([new]))
        assert api.get(f"{BASE}/reports/{report['id']}/file").data == sample("report_text_basic")[0]
        assert _by_name(_obs(api, report["id"]))["HbA1c"]["raw"]["value_text"] == "6.1"
    finally:
        crypto.set_keyring(crypto.KeyRing([old]))


# ------------------------------------------------------------- page & chatbot
def test_labs_page_has_no_inline_script(app):
    resp = app.test_client().get("/labs")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert '<script type="module" src="/static/app/' in html
    assert "<script>" not in html and "onclick" not in html
    assert "default-src 'self'" in resp.headers["Content-Security-Policy"]


def test_anonymous_chatbot_still_works(app):
    client = app.test_client()
    resp = client.post("/api/chat", json={"message": "what is asthma"})
    assert resp.status_code == 200 and resp.get_json()["response"]["intent"] == "condition_info"
    assert b"/labs" not in client.get("/").data      # two applications: neither page links the other (SEP-1)


def test_catalogue_endpoint(lab_api):
    data = lab_api.get(BASE + "/catalogue").get_json()
    assert len(data["tests"]) == 13 and data["review"]
    assert os.environ.get("PREVENTVITAL_ENV") == "testing"
