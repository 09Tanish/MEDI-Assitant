"""Knowledge registry on PostgreSQL (opt-in: PREVENTVITAL_TEST_POSTGRES_URL, disposable synthetic database)."""

from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy import create_engine, text

from .conftest import Api, MARROW, QUELLIN, ingest

POSTGRES_URL = os.environ.get("PREVENTVITAL_TEST_POSTGRES_URL")
pytestmark = pytest.mark.skipif(not POSTGRES_URL, reason="set PREVENTVITAL_TEST_POSTGRES_URL to run PostgreSQL tests")


@pytest.fixture()
def pg_app(tmp_path, monkeypatch):
    from app import create_app
    from preventvital.config import normalize_database_url

    base = normalize_database_url(POSTGRES_URL)
    schema = "pv_ktest_" + uuid.uuid4().hex[:8]
    admin = create_engine(base)
    with admin.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    url = f"{base}{'&' if '?' in base else '?'}options=-csearch_path%3D{schema}"
    monkeypatch.setenv("PREVENTVITAL_DATABASE_URL", url)
    app = create_app(
        db_path=str(tmp_path / "medibot.db"), env="testing", overrides={"KNOWLEDGE_DIR": str(tmp_path / "k")}
    )
    yield app
    app.extensions["preventvital"].db.dispose()
    with admin.begin() as conn:
        conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
    admin.dispose()


def test_registry_versioning_review_and_api_on_postgres(pg_app):
    assert pg_app.extensions["preventvital"].db.engine.dialect.name == "postgresql"
    key = ingest(pg_app, QUELLIN, approve=True)
    ingest(pg_app, MARROW)
    ingest(pg_app, QUELLIN.replace("48 hours", "24 hours"), approve=True)  # v2 replaces v1
    api = Api(pg_app)
    body = api.post("/api/v1/knowledge/ask", {"question": "How is the QX-7 panel collected?"}).get_json()
    assert body["status"] == "answered" and body["citations"][0]["version"] == 2
    detail = api.get(f"/api/v1/knowledge/sources/{key}").get_json()
    assert detail["source"]["version"] == 2
    assert api.get("/api/v1/knowledge/health").get_json()["documents"]["approved"] == 1
