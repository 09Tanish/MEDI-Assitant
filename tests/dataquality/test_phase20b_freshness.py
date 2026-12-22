"""Phase 20B (W16 / DQ-10): freshness research is recorded as reference only; no expiry is invented."""
from __future__ import annotations

import copy
import json
from datetime import datetime, timezone

import pytest

from preventvital.dataquality import freshness as F
from preventvital.dataquality import model as M
from tests.foundation.conftest import api, app, make_app  # noqa: F401
from tests.labs.conftest import consented

DATA = json.loads(F.PATH.read_text(encoding="utf-8"))


def test_no_test_has_an_age_limit_or_approval():
    assert DATA["status"] == "research_only_no_expiry_assigned" and DATA["approval"]["approved"] is False
    assert all(t["max_age_days"] is None and t["approved"] is False for t in DATA["tests"].values())


def test_every_reference_is_cited():
    refs = [r for t in DATA["tests"].values() for r in t.get("references", [])] + \
        [r for g in DATA["groups"].values() for r in g["references"]]
    assert len(refs) >= 6
    for r in refs:
        assert r["url"].startswith("https://") and (r.get("quote") or r.get("paraphrase")) and r["population"]
        assert len(r.get("source_sha256") or r.get("page_sha256")) == 64


def test_loader_refuses_an_unapproved_age_limit():
    bad = copy.deepcopy(DATA)
    bad["tests"]["hba1c"]["max_age_days"] = 180
    with pytest.raises(F.FreshnessPolicyError):
        F.validate(bad)
    bad = copy.deepcopy(DATA)
    bad["tests"]["creatinine"]["approved"] = True
    with pytest.raises(F.FreshnessPolicyError):
        F.validate(bad)


def test_reference_lookup_and_groups():
    r = F.reference("ldl_cholesterol")
    assert r["use"] == "research_reference_only" and r["max_age_days"] is None
    assert any("NG238" in x["source"] for x in r["references"])
    assert F.reference("tsh")["use"] == "no_reference_recorded"


def test_freshness_still_never_marks_old_results_without_an_approved_config():
    old = M.freshness({"sample": "2019-01-01"}, now=datetime(2026, 12, 20, tzinfo=timezone.utc))
    assert old["age_days"] > 2000 and old["too_old"] is None


def test_references_endpoint_requires_sign_in_and_returns_reference_data(app, api):  # noqa: F811
    from tests.foundation.conftest import Api
    assert Api(app).get("/api/v1/data-quality/references").status_code == 401
    consented(api)
    body = api.get("/api/v1/data-quality/references").get_json()
    assert body["analyte_conversions"]["clinical_use"] == "not_approved"
    assert body["freshness"]["status"] == "research_only_no_expiry_assigned"
    assert all(t["max_age_days"] is None for t in body["freshness"]["tests"])
