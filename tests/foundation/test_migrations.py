"""Alembic migrations: fresh install, legacy MediBot databases, downgrade, model drift, PostgreSQL."""
from __future__ import annotations

import os
import sqlite3
import uuid

import pytest
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from chatbot.storage import Database as LegacyDatabase
from preventvital import migrate
from preventvital.models import Base

FOUNDATION_TABLES = {"users", "roles", "user_roles", "auth_sessions", "password_reset_tokens", "user_profiles",
                     "consent_records", "audit_events", "data_deletion_requests"}
LAB_TABLES = {"lab_reports", "lab_extraction_jobs", "lab_observations", "lab_revisions"}   # migration 0003
KNOWLEDGE_TABLES = {"knowledge_documents", "knowledge_chunks"}                                 # migration 0004
INTERP_TABLES = {"clinical_rule_configs", "lab_interpretations"}                               # migration 0005
SCORE_TABLES = {"scoring_configs", "vital_score_snapshots", "vital_score_inputs"}                # migration 0006
RISK_TABLES = {"risk_rule_configs", "risk_evaluations", "risk_evaluation_inputs"}              # migration 0007
PROGRAM_TABLES = {"program_configs", "program_prioritization_policies", "program_evaluations",   # migration 0008
                  "program_evaluation_inputs", "program_enrollments", "program_activity_records"}
EVIDENCE_TABLES = {"knowledge_sources", "knowledge_claims", "knowledge_ingestion_errors"}       # migration 0009
HEALTH_TABLES = {"health_observations", "health_provenance_events", "health_calculations",       # migration 0010
                 "health_calculation_inputs", "health_lifestyle_records"}
ASSURANCE_TABLES = {"review_items", "review_decisions", "incident_reports", "release_gate_decisions"}  # 0011
VITA_TABLES = {"vita_conversations", "vita_messages"}                                             # migration 0012
REVIEW_WORKFLOW_TABLES = {"reviewer_credentials", "review_assignments", "review_item_events"}      # migration 0014
DATA_QUALITY_TABLES = {"dq_review_items", "dq_review_decisions", "lab_amendments"}                 # migration 0015
CARDIO_TABLES = {"cardio_model_approvals"}                                                           # migration 0018
CARE_TABLES = {"care_items"}                                                                           # migration 0019
AUDIT_SEAL_TABLES = {"audit_seals"}                                                                    # migration 0020
OPERATIONS_TABLES = {"knowledge_vectors", "stored_files", "chat_sessions", "chat_session_conversations"}   # migration 0022
GOVERNANCE_TABLES = {"service_controls", "pilot_invitations", "pilot_participants", "recovery_locks"}                     # migration 0023
ACCOUNT_SECURITY_TABLES = {"rate_limits", "staff_second_factors", "staff_recovery_codes"}               # migration 0021


def _tables(url):
    engine = create_engine(url)
    try:
        return set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


def _columns(url, table):
    engine = create_engine(url)
    try:
        return {c["name"] for c in inspect(engine).get_columns(table)}
    finally:
        engine.dispose()


def _check_upgrade_downgrade_cycle(url):
    migrate.upgrade(url)
    assert migrate.current_revision(url) == "0024"
    expected = (FOUNDATION_TABLES | LAB_TABLES | KNOWLEDGE_TABLES | INTERP_TABLES | SCORE_TABLES | RISK_TABLES
                | PROGRAM_TABLES | EVIDENCE_TABLES | HEALTH_TABLES | ASSURANCE_TABLES | VITA_TABLES
                | REVIEW_WORKFLOW_TABLES | DATA_QUALITY_TABLES | CARDIO_TABLES | CARE_TABLES | AUDIT_SEAL_TABLES
                | ACCOUNT_SECURITY_TABLES | OPERATIONS_TABLES | GOVERNANCE_TABLES)
    assert expected | {"conversations", "messages"} <= _tables(url)
    engine = create_engine(url)
    with engine.connect() as conn:
        roles = conn.execute(text("SELECT name FROM roles ORDER BY id")).scalars().all()
        assert roles == ["patient", "clinician", "admin"]
        diff = compare_metadata(MigrationContext.configure(conn, opts={"compare_type": True}), Base.metadata)
        assert diff == [], f"models and migrations differ: {diff}"
    engine.dispose()
    # Phase 13: every later migration is reversed one step at a time as well
    migrate.downgrade(url, "0017")
    assert not (CARDIO_TABLES & _tables(url))
    migrate.upgrade(url)
    assert CARDIO_TABLES <= _tables(url)
    migrate.downgrade(url, "0015")
    assert not ({"analysis"} & _columns(url, "lab_reports")) and not ({"evidence"} & _columns(url, "lab_observations"))
    assert DATA_QUALITY_TABLES <= _tables(url)
    migrate.upgrade(url)
    assert {"analysis"} <= _columns(url, "lab_reports") and {"evidence"} <= _columns(url, "lab_observations")
    migrate.downgrade(url, "0014")
    assert not (DATA_QUALITY_TABLES & _tables(url)) and REVIEW_WORKFLOW_TABLES <= _tables(url) and LAB_TABLES <= \
        _tables(url)
    migrate.downgrade(url, "0013")
    assert not (REVIEW_WORKFLOW_TABLES & _tables(url)) and ASSURANCE_TABLES <= _tables(url)
    migrate.downgrade(url, "0011")
    assert not (VITA_TABLES & _tables(url)) and ASSURANCE_TABLES <= _tables(url)
    migrate.downgrade(url, "0010")
    assert not (ASSURANCE_TABLES & _tables(url)) and HEALTH_TABLES <= _tables(url)
    migrate.downgrade(url, "0009")
    assert not (HEALTH_TABLES & _tables(url)) and EVIDENCE_TABLES <= _tables(url)
    migrate.downgrade(url, "0008")
    assert not (EVIDENCE_TABLES & _tables(url)) and PROGRAM_TABLES <= _tables(url)
    migrate.downgrade(url, "0007")
    assert not (PROGRAM_TABLES & _tables(url)) and RISK_TABLES <= _tables(url)
    migrate.downgrade(url, "0006")
    assert not (RISK_TABLES & _tables(url)) and SCORE_TABLES <= _tables(url)
    migrate.downgrade(url, "0005")
    assert not (SCORE_TABLES & _tables(url)) and INTERP_TABLES <= _tables(url)
    migrate.downgrade(url, "0004")
    assert not (INTERP_TABLES & _tables(url)) and KNOWLEDGE_TABLES <= _tables(url)
    migrate.downgrade(url, "0003")
    assert not (KNOWLEDGE_TABLES & _tables(url)) and LAB_TABLES <= _tables(url)
    migrate.downgrade(url, "0002")
    assert not (LAB_TABLES & _tables(url)) and FOUNDATION_TABLES <= _tables(url)
    migrate.upgrade(url)
    migrate.downgrade(url, "0001")
    assert not (FOUNDATION_TABLES & _tables(url))
    assert {"conversations", "messages"} <= _tables(url)
    migrate.upgrade(url)
    assert migrate.current_revision(url) == "0024"


def test_fresh_sqlite_upgrade_downgrade(tmp_path):
    _check_upgrade_downgrade_cycle(f"sqlite:///{tmp_path / 'fresh.db'}")


def test_legacy_medibot_database_is_preserved(tmp_path):
    path = tmp_path / "legacy.db"
    legacy = LegacyDatabase(path)        # database as created by MediBot before this PR
    conv = {"id": "a" * 32, "title": "Saved chat", "created_at": 1.0, "updated_at": 2.0,
            "messages": [{"role": "user", "text": "what is asthma", "ts": 1.0},
                         {"role": "bot", "text": "Asthma is ...", "ts": 1.5}]}
    legacy.save_conversation("b" * 32, conv)

    url = f"sqlite:///{path}"
    migrate.upgrade(url)
    assert migrate.current_revision(url) == "0024"
    con = sqlite3.connect(path)
    assert con.execute("SELECT title FROM conversations").fetchall() == [("Saved chat",)]
    assert con.execute("SELECT COUNT(*) FROM messages").fetchone() == (2,)
    con.close()
    loaded = LegacyDatabase(path).load_conversations("b" * 32)
    assert loaded[0]["messages"][0]["text"] == "what is asthma"


def test_app_start_on_legacy_database_keeps_chats(tmp_path):
    from app import create_app
    path = tmp_path / "legacy_app.db"
    LegacyDatabase(path).save_conversation("c" * 32, {"id": "d" * 32, "title": "Old", "created_at": 1.0,
                                                      "updated_at": 1.0, "messages": []})
    create_app(db_path=str(path), env="testing")
    assert sqlite3.connect(path).execute("SELECT title FROM conversations").fetchall() == [("Old",)]


def test_migration_is_idempotent(tmp_path):
    url = f"sqlite:///{tmp_path / 'twice.db'}"
    migrate.upgrade(url)
    migrate.upgrade(url)
    assert migrate.current_revision(url) == "0024"


POSTGRES_URL = os.environ.get("PREVENTVITAL_TEST_POSTGRES_URL")


@pytest.mark.skipif(not POSTGRES_URL, reason="set PREVENTVITAL_TEST_POSTGRES_URL to run PostgreSQL migration tests")
def test_postgresql_upgrade_downgrade_and_append_only():
    """Runs in an isolated schema of the given (disposable, synthetic) database."""
    from preventvital.config import normalize_database_url
    base = normalize_database_url(POSTGRES_URL)
    schema = "pv_test_" + uuid.uuid4().hex[:8]
    admin = create_engine(base)
    with admin.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    url = f"{base}{'&' if '?' in base else '?'}options=-csearch_path%3D{schema}"
    try:
        _check_upgrade_downgrade_cycle(url)
        engine = create_engine(url)
        with engine.begin() as conn:
            conn.execute(text("INSERT INTO audit_events (occurred_at, action, outcome) VALUES (now(), 't', 'success')"))
        with pytest.raises(Exception, match="append-only"):
            with engine.begin() as conn:
                conn.execute(text("UPDATE audit_events SET outcome='x'"))
        engine.dispose()
    finally:
        with admin.begin() as conn:
            conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


def test_upgrade_preserves_existing_records_across_the_latest_migrations(tmp_path):
    """Phase 13: a database holding (synthetic) accounts and reports at an earlier supported revision keeps them
    unchanged through downgrade of the newest migrations and the upgrade back to head."""
    from tests.foundation.conftest import Api
    from tests.interpretation.conftest import confirm_report
    from tests.labs.conftest import consented

    from app import create_app
    app = create_app(db_path=str(tmp_path / "pv.db"), env="testing")
    client = Api(app)
    consented(client, "keep.me@example.test")
    confirm_report(client)
    url = app.extensions["preventvital"].cfg["DATABASE_URL"]
    app.extensions["preventvital"].db.dispose()
    tables = ("users", "consent_records", "lab_reports", "lab_observations", "audit_events", "auth_sessions")

    # Phase 21 (0016) added lab_reports.analysis and lab_observations.evidence. A downgrade below 0016 removes them
    # (provenance is lost; every report, value and account is kept); after the upgrade back they are empty.
    # Phase 21B (0017) added lab_reports.upload_key_hmac (NULL for reports uploaded without an Idempotency-Key).
    added = {"lab_reports": ("analysis", "upload_key_hmac"), "lab_observations": ("evidence",),
             "auth_sessions": ("second_factor_at",)}      # 0021

    def snapshot():
        engine = create_engine(url)
        with engine.connect() as conn:
            out = {}
            for t in tables:
                rows = conn.execute(text(f"SELECT * FROM {t} ORDER BY 1")).mappings().all()  # nosec B608
                out[t] = [{k: v for k, v in r.items() if k not in added.get(t, ())} for r in rows]
        engine.dispose()
        return out

    def added_values():
        engine = create_engine(url)
        with engine.connect() as conn:
            out = {f"{t}.{c}": [r[0] for r in conn.execute(text(f"SELECT {c} FROM {t}"))]  # nosec B608
                   for t, cols in added.items() for c in cols}
        engine.dispose()
        return out

    before = snapshot()
    assert before["lab_observations"] and before["users"]
    assert any(v is not None for v in added_values()["lab_observations.evidence"])   # provenance was recorded
    migrate.downgrade(url, "0009")       # the state of a Phase 8B-era installation
    assert snapshot() == before
    migrate.upgrade(url)
    assert migrate.current_revision(url) == "0024" and snapshot() == before
    assert all(v is None for vs in added_values().values() for v in vs)


@pytest.fixture(params=["sqlite", "postgresql"])
def empty_url(request, tmp_path):
    """An empty database of each kind; PostgreSQL in an isolated schema of the (disposable, synthetic) test database."""
    if request.param == "sqlite":
        yield f"sqlite:///{tmp_path / 'pv.db'}"
        return
    if not POSTGRES_URL:
        pytest.skip("set PREVENTVITAL_TEST_POSTGRES_URL to run PostgreSQL migration tests")
    from preventvital.config import normalize_database_url
    base, schema = normalize_database_url(POSTGRES_URL), "pv_test_" + uuid.uuid4().hex[:8]
    admin = create_engine(base)
    with admin.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    yield f"{base}{'&' if '?' in base else '?'}options=-csearch_path%3D{schema}"
    with admin.begin() as conn:
        conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
    admin.dispose()


def test_approvals_from_before_0023_survive_and_count_for_nothing(empty_url):
    """RB-2: an item with one approval and one with two, recorded under the old rule. SYNTHETIC rows."""
    from sqlalchemy.orm import Session

    from preventvital.assurance import dual_review
    from preventvital.knowledge import content_policy  # noqa: F401  (registers the kind "document")
    now, checksum = "2026-12-01 10:00:00+00:00", "a" * 64
    migrate.upgrade(empty_url, "0022")
    engine = create_engine(empty_url)
    old = {
        "review_items": [{"id": f"i{n}", "item_type": "document", "ref": f"SYN-{n}", "version": 1, "title": "SYNTHETIC",
                          "content": "{}", "content_checksum": checksum, "required_reviewers": n, "status": "closed",
                          "created_by": "u0", "created_at": now} for n in (1, 2)],
        "review_decisions": [{"id": f"d{i}{u}", "item_id": f"i{i}", "reviewer_user_id": f"u{u}", "reviewer_name": "SYNTHETIC",
                              "qualification": "SYNTHETIC", "decision": "approve", "coi_declared": False,
                              "content_checksum": checksum, "created_at": now} for i, u in ((1, 1), (2, 1), (2, 2))],
        "reviewer_credentials": [{"id": f"c{u}", "user_id": f"u{u}", "qualification": "SYNTHETIC", "registration_body": "SYNTHETIC",
                                  "verification_ref": "SYNTHETIC", "scope": '["document"]', "status": "verified",
                                  "verified_by": "u9", "verified_at": now} for u in (1, 2)],
        "review_item_events": [{"id": "e1", "item_id": "i1", "event": "closed", "actor_user_id": "u9", "detail": "{}",
                                "created_at": now}],
    }
    with engine.begin() as conn:
        for t, rows in old.items():
            names = list(rows[0])
            conn.execute(text(f"INSERT INTO {t} ({', '.join(names)}) VALUES ({', '.join(':' + c for c in names)})"), rows)  # nosec B608

    def kept():
        with engine.connect() as conn:
            return {t: [dict(r) for r in conn.execute(text(f"SELECT {', '.join(rows[0])} FROM {t} ORDER BY id")).mappings()]  # nosec B608
                    for t, rows in old.items()}
    before = kept()
    migrate.upgrade(empty_url)
    assert kept() == before
    with Session(engine) as s:
        for ref in ("SYN-1", "SYN-2"):
            assert dual_review.problem(s, {}, "document", ref, 1, checksum) == "dual_approval_missing"
        assert dual_review.usable_credential(s, "u1", "document") is None      # has to be verified again
    # Somebody writes the link into the database afterwards: still no approval, the decisions have no counted place.
    with engine.begin() as conn:
        conn.execute(text("UPDATE review_items SET subject_kind='document', subject_key=ref, subject_version=1, "
                          "subject_digest=content_checksum"))
    with Session(engine) as s:
        for ref in ("SYN-1", "SYN-2"):
            assert dual_review.problem(s, {}, "document", ref, 1, checksum) is not None
    migrate.downgrade(empty_url, "0022")
    assert kept() == before
    engine.dispose()
