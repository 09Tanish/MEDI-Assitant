"""Phase 21 research view: admin-only, synthetic and operational figures kept apart, small counts suppressed."""
from __future__ import annotations

import json

from tests.assurance.conftest import ADMIN, PASSWORD, make_admin
from tests.labs.conftest import consented, sample, upload

URL = f"{ADMIN}/document-intelligence"


def _admin(app, new_api):
    make_admin(app, "admin-di@example.test")
    adm = new_api()
    assert adm.post("/api/v1/auth/login", {"email": "admin-di@example.test", "password": PASSWORD}).status_code == 200
    return adm


def test_admin_only(app, api, new_api):
    assert api.get(URL).status_code == 401
    api.register()
    assert api.get(URL).status_code == 403
    assert _admin(app, new_api).get(URL).status_code == 200


def test_operational_counts_are_aggregate_and_suppressed(app, api, new_api):
    consented(api)
    data, ext = sample("report_text_basic")
    upload(api, data, "Asha-Verma" + ext)
    d = _admin(app, new_api).get(URL).get_json()
    op = d["operational"]
    # one report and six results: the report count is below the threshold and is not shown exactly
    assert op["reports_by_status"]["review_required"] == {"count": None, "suppressed": True}
    assert op["observations"] == {"count": 6, "suppressed": False}
    blob = json.dumps(d)
    for secret in ("Asha", "Verma", "HbA1c", "6.1"):
        assert secret not in blob
    assert "synthetic" in d and d["synthetic"]["status"] in ("measured", "not_measured")


def test_missing_benchmark_file_is_not_measured(monkeypatch, tmp_path, app):
    from preventvital.assurance import dashboard
    monkeypatch.setattr(dashboard, "EVAL_DIR", tmp_path)
    with app.extensions["preventvital"].db.session_factory() as s:
        assert dashboard.document_intelligence(s)["synthetic"] == {"status": "not_measured"}
