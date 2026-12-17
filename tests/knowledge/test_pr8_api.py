"""PR 8 API: public topic navigation, role-checked admin endpoints, claim review and source candidates."""

from __future__ import annotations

import socket

import pytest
from sqlalchemy import select

from preventvital.knowledge.corpus_import import sync_claims, sync_register
from preventvital.models import ROLE_CLINICIAN
from tests.foundation.conftest import Api, make_admin
from tests.knowledge.conftest import make_user_with_role, session

ADMIN_GETS = [
    "/api/v1/admin/knowledge/corpus",
    "/api/v1/admin/knowledge/register",
    "/api/v1/admin/knowledge/coverage",
    "/api/v1/admin/knowledge/duplicates",
    "/api/v1/admin/knowledge/errors",
    "/api/v1/admin/knowledge/gaps",
    "/api/v1/admin/knowledge/claims",
    "/api/v1/admin/knowledge/evaluation",
    "/api/v1/admin/knowledge/profiles/condition/hypertension",
]


@pytest.fixture()
def setup(kapp):
    with session(kapp) as s:
        sync_register(s)
        sync_claims(s)
        s.commit()
    make_admin(kapp)
    make_user_with_role(kapp, ROLE_CLINICIAN, "clin@example.test")
    admin, clin, user, anon = Api(kapp), Api(kapp), Api(kapp), Api(kapp)
    admin.login("admin@example.test")
    clin.login("clin@example.test")
    user.register()
    return kapp, admin, clin, user, anon


def test_topics_are_public(setup):
    _app, _a, _c, _u, anon = setup
    body = anon.get("/api/v1/knowledge/topics").get_json()
    names = {c["condition_id"] for cat in body["categories"] for c in cat["conditions"]}
    assert "hypertension" in names and body["biomarkers"] > 0
    detail = anon.get("/api/v1/knowledge/topics/hypertension").get_json()
    assert set(detail) >= {"sources", "dimensions", "counts", "missing_note"}
    assert {"complete", "partial", "missing"} >= {d["status"] for d in detail["dimensions"].values()}
    assert anon.get("/api/v1/knowledge/topics/not-a-condition").status_code == 404


@pytest.mark.parametrize("path", ADMIN_GETS)
def test_admin_reads_need_admin_or_clinician(setup, path):
    _app, admin, clin, user, anon = setup
    assert anon.get(path).status_code == 401
    assert user.get(path).status_code == 403
    assert admin.get(path).status_code == 200
    assert clin.get(path).status_code == 200


def test_coverage_never_invents_content(setup):
    _app, admin, *_ = setup
    body = admin.get("/api/v1/admin/knowledge/coverage").get_json()
    t = body["conditions"]["totals"]
    assert t["complete"] + t["partial"] + t["missing"] > 0 and t["missing"] > 0
    acute = {k for k, v in body["biomarkers"].items() if v["clinical_context_required"]}
    assert any("troponin" in k for k in acute)


def test_only_clinicians_review_claims_and_only_the_shown_wording(setup):
    _app, admin, clin, user, _anon = setup
    claims = clin.get("/api/v1/admin/knowledge/claims?claim_type=emergency_action").get_json()["claims"]
    c = claims[0]
    assert c["review_status"] == "pending_review"
    path = "/api/v1/admin/knowledge/claims/" + c["claim_key"] + "/review"
    body = {"decision": "approved", "reviewer_name": "Dr Synthetic Reviewer, MD", "statement_sha": c["statement_sha"]}
    assert admin.post(path, body).status_code == 403
    assert user.post(path, body).status_code == 403
    assert clin.post(path, {**body, "statement_sha": "0" * 64}).status_code == 409
    assert clin.post(path, {**body, "reviewer_user_id": "x"}).status_code == 400
    assert clin.post(path, body).status_code == 200
    again = clin.get("/api/v1/admin/knowledge/claims?claim_type=emergency_action").get_json()["claims"]
    assert next(x for x in again if x["claim_key"] == c["claim_key"])["review_status"] == "approved"


def test_manifest_validation_rejects_approval_identity(setup):
    _app, admin, clin, *_ = setup
    rec = {
        "source_id": "synthetic_x",
        "doc_key": "synthetic/x",
        "method": "medlineplus_topic",
        "title": "Synthetic",
        "organization": "Org",
        "url": "https://medlineplus.gov/x.html",
        "category": "cardiovascular",
        "study_type": "summary",
        "copyright_status": "synthetic",
        "licensing_status": "public_domain",
        "license": "CC0",
    }
    ok = admin.post("/api/v1/admin/knowledge/manifests/validate", {"sources": [rec]})
    assert ok.status_code == 200, ok.get_json()
    assert ok.get_json()["valid"] is True
    bad = admin.post("/api/v1/admin/knowledge/manifests/validate", {"sources": [{**rec, "approved_by": "me"}]})
    assert bad.status_code == 400
    assert clin.post("/api/v1/admin/knowledge/manifests/validate", {"sources": [rec]}).status_code == 403


@pytest.mark.parametrize(
    "url",
    [
        "http://medlineplus.gov/a.html",
        "https://169.254.169.254/latest/meta-data",
        "https://localhost/a",
        "https://evil.example/a",
        "https://user:pw@medlineplus.gov/a",
    ],
)
def test_source_candidates_refuse_unsafe_urls(setup, url):
    _app, admin, *_ = setup
    r = admin.post(
        "/api/v1/admin/knowledge/source-candidates",
        {"url": url, "title": "Synthetic", "organization": "Org", "category": "cardiovascular"},
    )
    assert r.status_code == 400


def test_source_candidate_is_recorded_but_not_fetched(setup, monkeypatch):
    app, admin, clin, *_ = setup
    from preventvital.knowledge import acquisition
    from preventvital.knowledge.models import KnowledgeSource

    monkeypatch.setattr(
        acquisition.socket,
        "getaddrinfo",
        lambda host, port, proto=None: [(socket.AF_INET, 1, 6, "", ("93.184.216.34", port))],
    )
    monkeypatch.setattr(acquisition, "fetch", lambda *a, **k: pytest.fail("candidates must not be fetched"))
    body = {
        "url": "https://medlineplus.gov/synthetic.html",
        "title": "Synthetic",
        "organization": "Org",
        "category": "cardiovascular",
    }
    assert clin.post("/api/v1/admin/knowledge/source-candidates", body).status_code == 403
    r = admin.post("/api/v1/admin/knowledge/source-candidates", body)
    assert r.status_code == 201 and r.get_json()["acquisition_status"] == "pending"
    with session(app) as s:
        row = s.scalar(select(KnowledgeSource).where(KnowledgeSource.source_id == r.get_json()["source_id"]))
        assert row.licensing_status == "metadata_only" and row.corpus_sha256 is None


def test_corpus_import_is_admin_only_and_lands_pending(setup):
    _app, admin, clin, *_ = setup
    assert clin.post("/api/v1/admin/knowledge/corpus/import", {"category": "cardiac_arrest"}).status_code == 403
    r = admin.post("/api/v1/admin/knowledge/corpus/import", {"category": "cardiac_arrest"})
    assert r.status_code == 200 and r.get_json()["result"]["failed"] == 0
    docs = admin.get("/api/v1/admin/knowledge/documents?review_status=approved").get_json()
    assert docs["count"] == 0  # nothing is approved by importing


def test_pages_render(setup):
    _app, _a, _c, _u, anon = setup
    # Phase 12: the React page is served at the original path; the earlier page stays at /classic/<path>.
    for path in ("/knowledge", "/knowledge/admin"):
        r = anon.client.get(path)
        assert r.status_code == 200 and b'id="root"' in r.data
        r = anon.client.get("/classic" + path)
        assert r.status_code == 200 and b"<main" in r.data


def test_default_mode_env_is_validated(monkeypatch):
    from preventvital.config import ConfigError, load_config

    monkeypatch.setenv("PREVENTVITAL_KNOWLEDGE_DEFAULT_MODE", "hybrid")
    assert load_config("testing")["KNOWLEDGE_DEFAULT_MODE"] == "hybrid"
    monkeypatch.setenv("PREVENTVITAL_KNOWLEDGE_DEFAULT_MODE", "magic")
    with pytest.raises(ConfigError):
        load_config("testing")
    monkeypatch.delenv("PREVENTVITAL_KNOWLEDGE_DEFAULT_MODE")
    assert load_config("testing")["KNOWLEDGE_DEFAULT_MODE"] == "topic"
