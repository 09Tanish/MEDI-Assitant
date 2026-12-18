"""Phase 21 service/API: provenance, source viewing, mandatory verification, encryption and deletion (OCR-12..15)."""
from __future__ import annotations

import json

from sqlalchemy import select, text

from preventvital.labs import service
from preventvital.labs.models import LabObservation, LabReport
from preventvital.models import AuditEvent

from .conftest import cfg, consented, sample, upload

BASE = "/api/v1/labs"


def _obs(api, rid):
    return api.get(f"{BASE}/reports/{rid}/observations").get_json()["observations"]


def _require(app, rid, obs_id, fields):
    """Simulate an extraction-time uncertainty (as an OCR page would record) on one stored observation."""
    with app.extensions["preventvital"].db.session_factory() as s:
        o = s.get(LabObservation, obs_id)
        ev = dict(o.evidence or {})
        ev["required_fields"] = fields
        ev["uncertain_fields"] = sorted(set(ev.get("uncertain_fields") or []) | set(fields))
        o.evidence = ev
        service.refresh_report(s.get(LabReport, rid), cfg(app))
        s.commit()


def test_native_report_records_provenance_and_document_analysis(uploaded):
    api, report = uploaded
    rid = report["id"]
    detail = api.get(f"{BASE}/reports/{rid}").get_json()["report"]
    doc = detail["document"]
    assert doc["class"] == "native_text_pdf" and doc["coordinate_space"] == "pdf_points"
    assert doc["pages"][0]["route"] == "native_text"
    for o in _obs(api, rid):
        p = o["provenance"]
        assert p["page"] == 1 and len(p["bbox"]) == 4 and p["page_size"] == [595.0, 842.0]
        x0, y0, x1, y1 = p["bbox"]
        assert 0 <= x0 < x1 <= 595 and 0 <= y0 < y1 <= 842
        assert p["route"] == "native_text" and p["confidence"]["calibrated"] is False
        assert p["required_fields"] == [] and "needs_verification" not in o["blocking_warnings"]


def test_required_field_blocks_confirmation_until_verified(uploaded, app):
    api, report = uploaded
    rid = report["id"]
    api.patch(f"{BASE}/reports/{rid}/metadata", {"sample_date": "2026-03-12"})
    target = _obs(api, rid)[0]
    _require(app, rid, target["id"], ["value"])
    o = next(x for x in _obs(api, rid) if x["id"] == target["id"])
    assert "needs_verification" in o["blocking_warnings"] and o["provenance"]["open_required_fields"] == ["value"]
    resp = api.post(f"{BASE}/reports/{rid}/confirm", {})
    assert resp.status_code == 409 and target["id"] in resp.get_json()["observations"]
    # explicit verification of exactly that field (nothing is verified implicitly)
    url = f"{BASE}/reports/{rid}/observations/{target['id']}"
    assert api.patch(url, {"verified_fields": ["value"]}).status_code == 200
    o = next(x for x in _obs(api, rid) if x["id"] == target["id"])
    assert o["provenance"]["verified_fields"] == ["value"] and o["provenance"]["open_required_fields"] == []
    assert "needs_verification" not in o["blocking_warnings"]
    assert o["raw"]["value_text"] == target["raw"]["value_text"]      # verifying never changes the value
    revs = api.get(f"{BASE}/reports/{rid}/revisions").get_json()["revisions"]
    assert any("verified_fields" in (r.get("changes") or {}) for r in revs)


def test_correction_settles_a_required_field(uploaded, app):
    api, report = uploaded
    rid = report["id"]
    target = _obs(api, rid)[0]
    _require(app, rid, target["id"], ["unit"])
    assert api.patch(f"{BASE}/reports/{rid}/observations/{target['id']}", {"unit": "mg/dL"}).status_code == 200
    o = next(x for x in _obs(api, rid) if x["id"] == target["id"])
    assert "needs_verification" not in o["blocking_warnings"]


def test_verified_fields_are_validated(uploaded):
    api, report = uploaded
    rid = report["id"]
    oid = _obs(api, rid)[0]["id"]
    assert api.patch(f"{BASE}/reports/{rid}/observations/{oid}", {"verified_fields": ["everything"]}).status_code == 400
    assert api.patch(f"{BASE}/reports/{rid}/observations/{oid}", {"verified_fields": "value"}).status_code == 400


def test_page_and_source_images_are_private_and_audited(uploaded, app):
    api, report = uploaded
    rid = report["id"]
    oid = _obs(api, rid)[0]["id"]
    page = api.client.get(f"{BASE}/reports/{rid}/pages/1/image")
    assert page.status_code == 200 and page.mimetype == "image/png" and page.data[:8] == b"\x89PNG\r\n\x1a\n"
    assert page.headers["Cache-Control"] == "no-store" and "sandbox" in page.headers["Content-Security-Policy"]
    assert page.headers["X-Content-Type-Options"] == "nosniff" and float(page.headers["X-Render-Scale"]) > 0
    region = api.client.get(f"{BASE}/reports/{rid}/observations/{oid}/source")
    assert region.status_code == 200 and region.headers["Cache-Control"] == "no-store"
    assert api.client.get(f"{BASE}/reports/{rid}/pages/9/image").status_code == 404
    with app.extensions["preventvital"].db.session_factory() as s:
        actions = [e.action for e in s.scalars(select(AuditEvent).where(AuditEvent.action.like("lab.%view%")))]
        details = [e.details for e in s.scalars(select(AuditEvent).where(AuditEvent.action.like("lab.%view%")))]
    assert "lab.report.page_view" in actions and "lab.observation.source_view" in actions
    assert "HbA1c" not in json.dumps(details)


def test_source_images_are_owner_only(uploaded, new_api):
    owner, report = uploaded
    rid = report["id"]
    oid = _obs(owner, rid)[0]["id"]
    other = new_api()
    consented(other)
    assert other.client.get(f"{BASE}/reports/{rid}/pages/1/image").status_code == 404
    assert other.client.get(f"{BASE}/reports/{rid}/observations/{oid}/source").status_code == 404
    anon = new_api()
    assert anon.client.get(f"{BASE}/reports/{rid}/pages/1/image").status_code == 401


def test_new_columns_are_encrypted_at_rest(uploaded, app):
    api, report = uploaded
    rid = report["id"]
    with app.extensions["preventvital"].db.engine.connect() as c:
        analysis = c.execute(text("SELECT analysis FROM lab_reports WHERE id = :i"), {"i": rid}).scalar()
        q = text("SELECT evidence FROM lab_observations WHERE report_id = :i")
        evidence = c.execute(q, {"i": rid}).scalars().all()
    assert analysis and "native_text_pdf" not in analysis and "pdf_points" not in analysis
    assert evidence and all(e and "bbox" not in e and "HbA1c" not in e for e in evidence)


def test_delete_removes_analysis_and_page_access(uploaded, app):
    api, report = uploaded
    rid = report["id"]
    assert api.delete(f"{BASE}/reports/{rid}").status_code == 200
    with app.extensions["preventvital"].db.session_factory() as s:
        r = s.get(LabReport, rid)
        assert r is None or r.analysis is None
    assert api.client.get(f"{BASE}/reports/{rid}/pages/1/image").status_code == 404


def test_legacy_extractor_still_works(lab_api, app):
    cfg(app)["LAB_EXTRACTOR"] = "legacy"
    try:
        data, ext = sample("report_text_basic")
        rid = upload(lab_api, data, "synthetic" + ext).get_json()["report"]["id"]
        obs = _obs(lab_api, rid)
        assert len(obs) == 6 and all(o["provenance"] is None for o in obs)
    finally:
        cfg(app)["LAB_EXTRACTOR"] = "docintel"


def test_concurrent_corrections_keep_both_revisions(uploaded, new_api):
    """Two browsers of the same user correcting different results: both land, each with its own revision."""
    api, report = uploaded
    rid = report["id"]
    first, second = _obs(api, rid)[:2]
    other = new_api()
    other.client = api.client          # same session cookie, separate request sequence
    other.csrf = api.csrf
    assert api.patch(f"{BASE}/reports/{rid}/observations/{first['id']}", {"value": "1.0"}).status_code == 200
    assert other.patch(f"{BASE}/reports/{rid}/observations/{second['id']}", {"value": "2.0"}).status_code == 200
    now = {o["id"]: o for o in _obs(api, rid)}
    assert now[first["id"]]["corrections"]["value"] == "1.0" and now[second["id"]]["corrections"]["value"] == "2.0"


def test_interrupted_extraction_can_be_reprocessed(lab_api, app, monkeypatch):
    """A crash mid-extraction leaves the report retryable, with no partial observations."""
    def boom(*a, **k):
        raise RuntimeError("simulated worker crash")
    monkeypatch.setattr(service, "run_extraction", boom)
    data, ext = sample("report_text_basic")
    report = upload(lab_api, data, "synthetic" + ext).get_json()["report"]
    assert report["status"] == "failed" and report["error_code"] == "extraction_error"
    rid = report["id"]
    with app.extensions["preventvital"].db.session_factory() as s:
        r = s.get(LabReport, rid)
        assert not r.observations and r.analysis is None          # nothing half-written
    assert _obs(lab_api, rid) == []
    # the stored original is intact: once the worker is healthy again the report is retried and reads normally
    monkeypatch.undo()
    with app.extensions["preventvital"].db.session_factory() as s:
        r = s.get(LabReport, rid)
        r.status, r.error_code = "uploaded", None
        service.process_report(s, r, cfg(app))
        s.commit()
    assert len(_obs(lab_api, rid)) == 6


def test_correction_flows_into_data_quality_without_stale_values(uploaded):
    # OCR-15: the data-quality view is rebuilt from the stored layers, so a correction made during review replaces
    # the current value at once; the original extraction stays visible and the change is attributed to the patient.
    api, report = uploaded
    rid = report["id"]
    target = _obs(api, rid)[0]
    original = target["raw"]["value_text"]
    corrected = "123.4" if original != "123.4" else "99.9"
    assert api.patch(f"{BASE}/reports/{rid}/observations/{target['id']}", {"value": corrected}).status_code == 200
    views = api.get("/api/v1/data-quality/observations").get_json()["observations"]
    v = next(x for x in views if x["observation_id"] == target["id"])
    assert str(v["value"]) == corrected
    hist = api.get(f"/api/v1/data-quality/observations/{target['id']}/history").get_json()
    text = json.dumps(hist)
    assert original in text and "patient_corrected" in text


def test_stored_warnings_match_a_later_refresh_row_by_row(uploaded, app):
    """Regression (Phase 21 finding): warnings derived during processing were keyed by observation id before the
    rows had ids, so every row received the last row's warnings. Each stored row must equal its own recomputation."""
    api, report = uploaded
    rid = report["id"]
    stored = {o["id"]: sorted(w["code"] for w in o["warnings"]) for o in _obs(api, rid)}
    assert len(stored) > 1
    with app.extensions["preventvital"].db.session_factory() as s:
        rows = s.scalars(select(LabObservation).where(LabObservation.report_id == rid)).all()
        for o in rows:
            assert sorted(service._effective_result(o, cfg(app)).warnings) == stored[o.id] or \
                "conflicting_values" in stored[o.id]   # cross_check is report-wide
        service.refresh_report(s.get(LabReport, rid), cfg(app))
        assert {o.id: sorted(o.warnings or []) for o in rows} == stored


def test_rows_with_different_findings_keep_their_own_warnings(lab_api):
    """Rows with different findings (ambiguous decimal, no interval, none) must not share warnings after upload."""
    data, ext = sample("report_edge_cases")
    resp = upload(lab_api, data, "synthetic" + ext)
    assert resp.status_code == 201, resp.get_json()
    obs = _obs(lab_api, resp.get_json()["report"]["id"])
    by_name = {o["raw"]["printed_name"]: {w["code"] for w in o["warnings"]} for o in obs}
    assert "ambiguous_decimal" in by_name["TSH"]
    assert "missing_reference_range" in by_name["Apolipoprotein B"]
    assert not by_name["Vitamin B12"] & {"ambiguous_decimal", "missing_reference_range", "unmapped_test"}
