"""Knowledge HTTP API: anonymous Q&A, sources, health, admin authorization, audit and isolation."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from preventvital.knowledge.service import get_service
from preventvital.knowledge.vectorstore import VectorStoreUnavailable
from preventvital.models import ROLE_CLINICIAN, AuditEvent

from .conftest import INJECTION, MARROW, QUELLIN, Api, ingest, kconfig, make_admin, make_user_with_role, upload_doc

Q = "How is the QX-7 panel collected?"


@pytest.fixture()
def kapi(make_app, tmp_path):
    app = make_app(**kconfig(tmp_path))
    ingest(app, QUELLIN, approve=True)
    ingest(app, MARROW)  # pending: invisible unless unreviewed content is allowed
    return Api(app)


def test_anonymous_question_gets_cited_answer(kapi):
    resp = kapi.post("/api/v1/knowledge/ask", {"question": Q})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == "answered" and body["citations"] and body["unreviewed"] is False
    chunk = kapi.get(f"/api/v1/knowledge/chunks/{body['citations'][0]['chunk_id']}").get_json()
    assert chunk["source"]["review_status"] == "approved" and "QX-7" in chunk["chunk"]["text"]
    assert "reviewer_name" not in chunk["source"]  # staff identity is admin-only


def test_ask_requires_csrf_and_validates_input(kapi):
    assert kapi.post("/api/v1/knowledge/ask", {"question": Q}, csrf=False).status_code in (400, 403)
    assert kapi.post("/api/v1/knowledge/ask", {"question": ""}).status_code == 400
    assert kapi.post("/api/v1/knowledge/ask", {"question": "x" * 1001}).status_code == 400
    assert kapi.post("/api/v1/knowledge/ask", {"question": Q, "mode": "magic"}).status_code == 400
    assert kapi.post("/api/v1/knowledge/ask", {"question": Q, "user_id": "x"}).status_code == 400


def test_ask_is_rate_limited(make_app, tmp_path):
    app = make_app(
        **kconfig(tmp_path),
        RATE_LIMITS={**make_app().extensions["preventvital"].cfg["RATE_LIMITS"], "knowledge_ask": (2, 60)},
    )
    a = Api(app)
    answers = [a.post("/api/v1/knowledge/ask", {"question": Q}) for _ in range(3)]
    assert [r.status_code for r in answers] == [200, 200, 429]
    refused = answers[-1].get_json()["error"]          # not read, and it could have been a call for help
    assert "112" in refused and "14416" in refused and "not read" in refused


def test_emergency_over_api(kapi):
    body = kapi.post("/api/v1/knowledge/ask", {"question": "My father collapsed and is not breathing"}).get_json()
    assert body["status"] == "emergency" and body["response"]["emergency"]["number"] == "112"


def test_unsupported_question_falls_back(kapi):
    body = kapi.post("/api/v1/knowledge/ask", {"question": "What is marrowfern tea?"}).get_json()
    assert body["status"] == "insufficient_evidence"  # only in a pending (unapproved) document


def test_sources_categories_and_visibility(kapi):
    sources = kapi.get("/api/v1/knowledge/sources").get_json()["sources"]
    assert [s["title"] for s in sources] == ["Quellin index explainer (synthetic test document)"]
    key = sources[0]["doc_key"]
    detail = kapi.get(f"/api/v1/knowledge/sources/{key}").get_json()
    assert len(detail["chunks"]) == 2 and detail["source"]["checksum"]
    pending = "synthetic-test-organisation/marrowfern-tea-habits-synthetic-test-document"
    assert kapi.get(f"/api/v1/knowledge/sources/{pending}").status_code == 404
    assert kapi.get("/api/v1/knowledge/chunks/doesnotexist").status_code == 404
    cats = kapi.get("/api/v1/knowledge/categories").get_json()["categories"]
    assert cats == [{"category": "synthetic_tests", "documents": 1}]


def test_health_and_readiness(kapi, make_app, tmp_path):
    h = kapi.get("/api/v1/knowledge/health").get_json()
    assert h["ready"] is True and h["documents"] == {"approved": 1, "pending_review": 1, "rejected": 0}
    assert h["semantic_model"] is False and "vector_store_error" not in h
    assert kapi.get("/api/v1/knowledge/ready").status_code == 200
    from app import create_app

    other = tmp_path / "other"
    other.mkdir()
    empty = Api(create_app(db_path=str(other / "pv.db"), env="testing", overrides=kconfig(other)))
    assert empty.get("/api/v1/knowledge/ready").status_code == 503


ADMIN_CALLS = [
    ("GET", "/api/v1/admin/knowledge/documents", None),
    ("GET", "/api/v1/admin/knowledge/health", None),
    ("POST", "/api/v1/admin/knowledge/reindex", {}),
    ("POST", "/api/v1/admin/knowledge/import-medibot", {}),
    ("DELETE", "/api/v1/admin/knowledge/documents/a/b", None),
    (
        "POST",
        "/api/v1/admin/knowledge/documents/a/b/review",
        {"decision": "approved", "reviewer_name": "X Y", "version": 1},
    ),
]


@pytest.mark.parametrize("method,path,body", ADMIN_CALLS)
def test_admin_endpoints_reject_anonymous_and_patients(kapi, method, path, body):
    assert kapi._call(method, path, json=body).status_code == 401
    kapi.register()
    assert kapi._call(method, path, json=body).status_code == 403
    assert upload_doc(kapi, QUELLIN.encode(), "q.md").status_code == 403


def _login_as(app, role_fn, email):
    role_fn(app, email)
    a = Api(app)
    assert a.login(email).status_code == 200
    return a


def test_admin_ingest_list_reindex_delete_and_audit(kapi):
    admin = _login_as(kapi.app, make_admin, "kadmin@example.test")
    doc = INJECTION.encode()
    resp = upload_doc(admin, doc, "leaflet.md")
    assert resp.status_code == 201, resp.get_json()
    body = resp.get_json()
    assert body["outcome"] == "created" and body["document"]["flagged_chunks"] == 1 and body["indexed"]
    assert upload_doc(admin, doc, "leaflet.md").get_json()["outcome"] == "unchanged"
    bad = upload_doc(admin, b"Some text long enough to pass the minimum length check.", "x.txt", title="Only title")
    assert bad.status_code == 400 and bad.get_json()["code"] == "invalid_metadata"
    assert upload_doc(admin, doc, "leaflet.md", reviewer="me").status_code == 400  # unknown form field
    assert upload_doc(admin, b"MZ\x90\x00", "x.exe").get_json()["code"] == "unsupported_format"

    listing = admin.get("/api/v1/admin/knowledge/documents?review_status=pending_review").get_json()
    assert {d["review_status"] for d in listing["documents"]} == {"pending_review"} and listing["count"] == 2
    # an admin is not a clinical reviewer
    key = body["document"]["doc_key"]
    assert (
        admin.post(
            f"/api/v1/admin/knowledge/documents/{key}/review",
            {"decision": "approved", "reviewer_name": "Admin", "version": 1},
        ).status_code
        == 403
    )
    assert admin.post("/api/v1/admin/knowledge/reindex", {}).get_json()["result"]["approved_vectors"] == 2
    assert admin.delete(f"/api/v1/admin/knowledge/documents/{key}").status_code == 200
    assert admin.delete(f"/api/v1/admin/knowledge/documents/{key}").status_code == 404

    s = kapi.app.extensions["preventvital"].db.session_factory()
    actions = {e.action for e in s.scalars(select(AuditEvent)).all()}
    s.close()
    assert {
        "knowledge.document.ingest",
        "knowledge.reindex",
        "knowledge.document.delete",
        "knowledge.documents.list",
        "authz.denied",
    } <= actions


def test_clinician_review_flow(kapi):
    clin = _login_as(kapi.app, lambda app, e: make_user_with_role(app, ROLE_CLINICIAN, e), "clin@example.test")
    key = "synthetic-test-organisation/marrowfern-tea-habits-synthetic-test-document"
    path = f"/api/v1/admin/knowledge/documents/{key}/review"
    assert clin.post(path, {"decision": "approved", "reviewer_name": "Dr Synthetic"}).status_code == 400  # version
    assert clin.post(path, {"decision": "approved", "reviewer_name": "Dr Synthetic", "version": 9}).status_code == 409
    assert clin.post(path, {"decision": "nope", "reviewer_name": "Dr Synthetic", "version": 1}).status_code == 400
    ok = clin.post(
        path,
        {
            "decision": "approved",
            "reviewer_name": "Dr Synthetic, MBBS (synthetic)",
            "version": 1,
            "note": "Synthetic review for tests",
        },
    )
    assert ok.status_code == 200 and ok.get_json()["document"]["reviewer_name"].startswith("Dr Synthetic")
    assert clin.post("/api/v1/admin/knowledge/reindex", {}).status_code == 403  # clinicians don't manage the index
    anon = Api(kapi.app)
    assert (
        anon.post("/api/v1/knowledge/ask", {"question": "What is marrowfern tea?"}).get_json()["status"] == "answered"
    )


def test_questions_are_not_stored_or_logged(kapi, caplog):
    secret = "Quellin index for synthetic-person-zz9"
    with caplog.at_level("DEBUG"):
        kapi.post("/api/v1/knowledge/ask", {"question": secret})
    assert "zz9" not in caplog.text
    s = kapi.app.extensions["preventvital"].db.session_factory()
    assert all("zz9" not in str(e.details) for e in s.scalars(select(AuditEvent)).all())
    s.close()


def test_index_failure_degrades_and_never_touches_medibot(kapi, monkeypatch):
    svc = get_service(kapi.app)

    def outage(*_a, **_k):
        raise VectorStoreUnavailable("synthetic outage")

    svc._store = None
    svc._retrievers.clear()
    monkeypatch.setattr("preventvital.knowledge.service.DatabaseVectorStore", outage)
    body = kapi.post("/api/v1/knowledge/ask", {"question": Q}).get_json()
    assert body["status"] == "answered" and body["retrieval"]["semantic_available"] is False

    monkeypatch.setattr(svc, "search", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    fail = kapi.post("/api/v1/knowledge/ask", {"question": Q})
    assert fail.status_code == 503 and "112" in fail.get_json()["error"]
    # the original anonymous chatbot is unaffected
    chat = kapi.client.post("/api/chat", json={"message": "What is hypertension?"})
    assert chat.status_code == 200 and chat.get_json()["response"]["intent"]
    em = kapi.client.post("/api/chat", json={"message": "I have severe chest pain"}).get_json()
    assert em["response"]["intent"] == "emergency"


def test_page_is_served_and_the_other_application_does_not_link_it(kapi):
    page = kapi.client.get("/knowledge")
    assert page.status_code == 200 and b'id="root"' in page.data and b"112" in page.data
    assert b'href="/knowledge"' not in kapi.client.get("/").data


def test_cli_commands(make_app, tmp_path):
    app = make_app(**kconfig(tmp_path))
    runner = app.test_cli_runner()
    doc = tmp_path / "q.md"
    doc.write_text(QUELLIN)
    out = runner.invoke(args=["preventvital", "knowledge", "ingest", str(doc)])
    assert out.exit_code == 0 and "created" in out.output
    key = "synthetic-test-organisation/quellin-index-explainer-synthetic-test-document"
    bad = runner.invoke(
        args=[
            "preventvital",
            "knowledge",
            "review",
            key,
            "--decision",
            "approved",
            "--reviewer-email",
            "nobody@example.test",
            "--reviewer-name",
            "X",
            "--version",
            "1",
        ]
    )
    assert bad.exit_code != 0 and "clinician" in bad.output
    make_user_with_role(app, ROLE_CLINICIAN, "clin2@example.test")
    ok = runner.invoke(
        args=[
            "preventvital",
            "knowledge",
            "review",
            key,
            "--decision",
            "approved",
            "--reviewer-email",
            "clin2@example.test",
            "--reviewer-name",
            "Dr Synthetic",
            "--version",
            "1",
        ]
    )
    assert ok.exit_code == 0, ok.output
    assert "approved" in runner.invoke(args=["preventvital", "knowledge", "list"]).output
    assert '"approved_vectors": 2' in runner.invoke(args=["preventvital", "knowledge", "reindex"]).output
    assert "QX-7" in runner.invoke(args=["preventvital", "knowledge", "search", "QX-7 panel"]).output
    assert '"ready": true' in runner.invoke(args=["preventvital", "knowledge", "health"]).output
    assert runner.invoke(args=["preventvital", "knowledge", "delete", key]).exit_code == 0
    imp = runner.invoke(args=["preventvital", "knowledge", "import-medibot"])
    assert imp.exit_code == 0 and "pending_review" in imp.output
