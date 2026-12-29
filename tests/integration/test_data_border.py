"""SEP-4: MediBot has a database role of its own that cannot read a health table, and what was deleted stays deleted after a restore
(docs/architecture/PREVENTVITAL_MEDIBOT_SEPARATION.md, section 20). Real PostgreSQL roles where PREVENTVITAL_TEST_POSTGRES_URL is
set; every person, message and approval is SYNTHETIC."""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ProgrammingError

from chatbot.knowledge_retriever import DEFAULT_KB_PATH
from preventvital.assurance.models import ServiceControl
from preventvital.config import BOTH, MEDIBOT, PREVENTVITAL, ConfigError, default_file
from preventvital.core import audit_seal, recovery
from preventvital.core.db import independent_session, transaction
from preventvital.core.models import AuditEvent
from preventvital.knowledge.corpus_import import sync_claims
from preventvital.knowledge.service import get_service
from preventvital import data_access
from tests.foundation.conftest import Api
from tests.integration.test_backup_postgres import backup, backup_key, needs_pg, pg_db  # noqa: F401
from tests.integration.test_content_release_policy import ASTHMA, World
from tests.integration.test_recovery_lock import finish
from tests.production import ENV

ROOT = Path(__file__).resolve().parents[2]
REG = json.loads((ROOT / "governance/applications.json").read_text(encoding="utf-8"))["tables"]
CHATS = set(REG["medibot"])
CHEST = "I have crushing chest pain and cannot breathe"
PASSWORD = "synthetic-role-password"
BOT_KEY, SIGNING = Fernet.generate_key().decode(), "synthetic-signing-key-of-medibot-alone-1111111"
HTTPS = {"base_url": "https://localhost"}


# ------------------------------------------------------------------------------------------------- the list itself
def test_the_list_names_no_health_table_and_no_account():
    from preventvital.models import Base
    named, tables = set(data_access.rights()), Base.metadata.tables
    assert named - {"alembic_version"} <= CHATS | set(REG["shared"]), "a table of PreventVital alone"
    assert not named & {"users", "roles", "user_roles", "auth_sessions", "password_reset_tokens", "staff_second_factors", "staff_recovery_codes",
                        "rate_limits", "incident_reports", "knowledge_vectors"}
    for name, r in data_access.rights().items():
        assert set(r["rights"]) <= {"SELECT", "INSERT", "UPDATE", "DELETE"} and r["why"], name
        assert name in CHATS or not {"UPDATE", "DELETE"} & set(r["rights"]), f"only its own tables may be changed: {name}"
        if name != "alembic_version":
            assert {*r.get("read", ()), *([r["number"]] if r.get("number") else [])} <= set(tables[name].columns.keys()), name
    assert data_access.rights()["audit_events"]["rights"] == ["INSERT"] and "content" not in data_access.rights()["review_items"]["read"]


# ------------------------------------------------------------------------------------------ SQLite: a file for each
def test_without_an_address_each_application_has_its_own_file_and_nothing_is_moved(tmp_path, caplog):
    names = [default_file(a, tmp_path).name for a in (BOTH, PREVENTVITAL, MEDIBOT)]
    assert names == ["medibot.db", "preventvital.db", "medibot_alone.db"] and not caplog.records and not any(tmp_path.iterdir())
    (tmp_path / "medibot.db").write_bytes(b"what the joint start saved")
    with caplog.at_level(logging.WARNING):
        assert default_file(MEDIBOT, tmp_path).name == "medibot_alone.db"
    assert "nothing was moved" in caplog.text and "MEDIBOT_DATABASE_URL" in caplog.text
    assert [p.name for p in tmp_path.iterdir()] == ["medibot.db"] and (tmp_path / "medibot.db").read_bytes() == b"what the joint start saved"


def _bot_env(monkeypatch, url: str, folder: Path) -> None:
    for k in [k for k in os.environ if k.startswith(("PREVENTVITAL_", "MEDIBOT_")) and not k.startswith(("PREVENTVITAL_TEST", "PREVENTVITAL_BACKUP"))]:
        monkeypatch.delenv(k)
    for k, v in {"MEDIBOT_ENV": "production", "MEDIBOT_SECRET_KEY": SIGNING, "MEDIBOT_DATA_KEYS": BOT_KEY, "MEDIBOT_DATABASE_URL": url,
                 "MEDIBOT_SAFEKEEPING_DIR": str(folder)}.items():
        monkeypatch.setenv(k, v)
    from preventvital.knowledge import emergency_model
    monkeypatch.setattr(emergency_model, "problem", lambda _folder: None)


def test_medibot_in_production_refuses_a_file_with_accounts(monkeypatch, tmp_path):
    import medibot_app
    url = f"sqlite:///{tmp_path}/one.db"
    import app as joint
    monkeypatch.setenv("PREVENTVITAL_DATABASE_URL", url)
    both = joint.create_app(env="testing", overrides={"KNOWLEDGE_DIR": str(tmp_path / "k")})
    _bot_env(monkeypatch, url, tmp_path / "safe")
    monkeypatch.setenv("MEDIBOT_ALLOW_SQLITE", "1")
    medibot_app.create_app()
    Api(both).register("somebody@example.test")
    with pytest.raises(ConfigError, match="holds the accounts of PreventVital"):
        medibot_app.create_app()


# ----------------------------------------------------------------------------------- neither answers for the other
def test_neither_application_answers_for_the_conversation_numbers_of_the_other(tmp_path):
    import app as joint
    app = joint.create_app(db_path=str(tmp_path / "one.db"), env="testing", overrides={"KNOWLEDGE_DIR": str(tmp_path / "k")})
    api = Api(app)
    api.register("two.chats@example.test")
    for purpose in ("health_data_storage", "conversation_memory"):
        api.grant(purpose)
    api.client.post("/api/settings", json={"persist": True})
    bot = api.client.post("/api/chat", json={"message": "hello from the anonymous chat"}).get_json()["conversation"]["id"]
    r = api.post("/api/v1/vita/messages", {"message": "What are the symptoms of asthma?"}).get_json()
    vita = [c["id"] for c in api.get("/api/v1/vita/conversations").get_json()["conversations"]]
    assert vita, r
    assert api.get(f"/api/v1/vita/conversations/{bot}").status_code == api.delete(f"/api/v1/vita/conversations/{bot}").status_code == 404
    assert api.client.get(f"/api/conversations/{vita[0]}").status_code == 404
    api.client.delete(f"/api/conversations/{vita[0]}")          # says "deleted" for any number, as always, and deletes nothing here
    r = api.client.post("/api/chat", json={"message": "hello", "conversation_id": vita[0]})
    assert r.status_code == 404 or r.get_json()["conversation"]["id"] != vita[0]
    assert [c["id"] for c in api.get("/api/v1/vita/conversations").get_json()["conversations"]] == vita and api.client.get(f"/api/conversations/{bot}").status_code == 200


# ---------------------------------------------------------------------------------------------- PostgreSQL: the wall
class Border:
    """One database with PreventVital's role (the owner) and a role for MediBot, as on a server."""

    def __init__(self, new_db, monkeypatch, tmp):
        self.new_db, self.patch, self.tmp = new_db, monkeypatch, tmp
        self.safe, self.role = tmp / "safe", "pv_bot_" + os.urandom(4).hex()
        self.url = new_db()
        self.owner = create_engine(self.url)
        with self.owner.begin() as conn:
            conn.execute(text(f"CREATE ROLE {self.role} LOGIN PASSWORD '{PASSWORD}'"))

    def bot_url(self, url=None):
        return make_url(url or self.url).set(username=self.role, password=PASSWORD).render_as_string(hide_password=False)

    def preventvital(self, url=None, module="preventvital_app", **more):
        self.patch.setenv("PREVENTVITAL_DATABASE_URL", url or self.url)
        self.patch.setenv("PREVENTVITAL_SAFEKEEPING_DIR", str(self.safe))
        return __import__(module).create_app(env="testing", overrides={"KNOWLEDGE_DIR": str(self.tmp / "k"), "LAB_STORAGE_DIR": str(
            self.tmp / "labs"), **more})

    def medibot(self, url=None, env="testing", **more):
        import medibot_app
        _bot_env(self.patch, url or self.bot_url(), self.safe)
        self.patch.setenv("MEDIBOT_ENV", env)
        return medibot_app.create_app(overrides=more or None)


@pytest.fixture()
def border(pg_db, monkeypatch, tmp_path):  # noqa: F811
    b = Border(pg_db, monkeypatch, tmp_path)
    admin = create_engine(os.environ["PREVENTVITAL_TEST_POSTGRES_URL"].replace("postgresql://", "postgresql+psycopg://"))
    yield b
    with b.owner.begin() as conn:
        conn.execute(text(f"DROP OWNED BY {b.role}"))
    b.owner.dispose()
    for url in getattr(b, "more", []):
        e = create_engine(url)
        with e.begin() as conn:
            conn.execute(text(f"DROP OWNED BY {b.role}"))
        e.dispose()
    with admin.begin() as conn:
        conn.execute(text(f"DROP ROLE {b.role}"))
    admin.dispose()


@needs_pg
def test_the_database_refuses_medibot_every_table_that_is_not_in_the_list(border):
    app = border.preventvital()
    Api(app).register("has.records@example.test")
    assert data_access.give(border.owner, border.role) == {"more": [], "less": []}
    tables = inspect(border.owner).get_table_names()
    bot, tried = create_engine(border.bot_url()), 0

    def allowed(statement):
        with bot.connect() as conn:
            try:
                conn.execute(text(statement))
                return True
            except ProgrammingError as exc:
                assert "permission denied" in str(exc) or "must be owner" in str(exc), statement
                return False
    assert {"users", "lab_reports", "lab_observations", "health_observations", "user_profiles", "consent_records", "vita_messages"} <= set(tables)
    for t in tables:
        column = inspect(border.owner).get_columns(t)[0]["name"]
        want = data_access.rights().get(t, {"rights": []})["rights"]
        for right, statement in {"SELECT": f'SELECT * FROM "{t}" LIMIT 1', "INSERT": f'INSERT INTO "{t}" DEFAULT VALUES',
                                 "UPDATE": f'UPDATE "{t}" SET "{column}" = NULL WHERE false', "DELETE": f'DELETE FROM "{t}" WHERE false',
                                 "TRUNCATE": f'TRUNCATE "{t}"'}.items():
            tried += 1
            if right == "INSERT" and right in want:
                continue                                        # an empty row is refused for its content, not for the right
            assert allowed(statement) is (right in want), (t, right)
    assert tried == 5 * len(tables) == 355
    for statement in ("SELECT email FROM users", "SELECT action FROM audit_events", "SELECT content FROM review_items", "SELECT text FROM knowledge_chunks",
                      f"GRANT SELECT ON users TO {border.role}", "CREATE TABLE own (id int)", "ALTER TABLE users ADD x int",
                      "UPDATE recovery_locks SET released_at = now()", f"ALTER ROLE {border.role} SUPERUSER", "SELECT pg_read_file('/etc/passwd')",
                      "SELECT nextval('service_controls_seq_seq')"):
        if statement.startswith("GRANT"):       # PostgreSQL refuses it, or warns that nothing was given
            with bot.begin() as conn:
                try:
                    conn.execute(text(statement))
                except ProgrammingError:
                    conn.rollback()
            assert not allowed("SELECT email FROM users")
        else:
            with bot.connect() as conn, pytest.raises(ProgrammingError, match="permission denied|must be owner"):
                conn.execute(text(statement))
    bot.dispose()


@needs_pg
def test_medibot_does_all_its_work_with_its_own_role(border):
    app = border.preventvital()
    data_access.give(border.owner, border.role)
    bot = border.medibot()
    c = bot.test_client()
    assert c.post("/api/settings", json={"persist": True}).status_code == 200
    for words in ("first saved words", "second saved words"):
        assert c.post("/api/chat", json={"message": words}).status_code == 200
    one = c.get("/api/conversations").get_json()["conversations"][0]["id"]
    assert " saved words" in c.get(f"/api/conversations/{one}").get_json()["messages"][0]["text"]
    assert "112" in str(c.post("/api/chat", json={"message": CHEST}).get_json()["response"])
    run = bot.test_cli_runner()
    for args, words in ((["migrate"], "at revision"), (["maintenance"], "saved_chats: 0"), (["rotate-encryption"], "older key: 0")):
        r = run.invoke(args=["medibot", *args])
        assert r.exit_code == 0 and words in r.output, r.output
    assert not bot.extensions["medibot_store"].degraded
    assert c.delete(f"/api/conversations/{one}").status_code == 200
    assert f"chat:{one}" in (border.safe / ".erased-accounts").read_text()
    with border.owner.connect() as conn:
        assert one not in conn.execute(text("SELECT id FROM conversations")).scalars().all()
        assert conn.execute(select(AuditEvent.outcome).where(AuditEvent.action == "security.key_rotation")).scalars().all() == ["success"]
    # PreventVital works as before in the same database, and still ends chats that are too old
    out = app.test_cli_runner().invoke(args=["preventvital", "maintenance"])
    assert out.exit_code == 0, out.output


@needs_pg
def test_medibot_in_production_starts_with_its_own_role_and_with_no_wider_one(border):
    border.preventvital()
    with pytest.raises(ConfigError, match="right.s. it must not have") as err:
        border.medibot(border.url, "production")
    assert PASSWORD not in str(err.value)
    # no rights yet: it starts, answers emergencies and says that it is not ready
    c = border.medibot(env="production").test_client()
    r = c.get("/api/ready", **HTTPS)
    assert r.status_code == 503 and r.get_json()["checks"]["database_access"]["code"] == "database_access_incomplete"
    assert "112" in c.post("/api/chat", json={"message": CHEST}, **HTTPS).get_data(as_text=True)
    data_access.give(border.owner, border.role)
    c = border.medibot(env="production").test_client()
    checks = c.get("/api/ready", **HTTPS).get_json()["checks"]
    assert checks["database_access"] == {"status": "ok"} and checks["database"]["status"] == checks["recovery"]["status"] == "ok"
    # one right more, also on a single column, while it runs: not ready; and it does not start again
    with border.owner.begin() as conn:
        conn.execute(text(f"GRANT SELECT (email) ON users TO {border.role}"))
    r = c.get("/api/ready", **HTTPS).get_json()["checks"]["database_access"]
    assert r == {"status": "error", "code": "database_access_too_wide"}, "a code only, no names"
    with pytest.raises(ConfigError, match="SELECT on users.email"):
        border.medibot(env="production")
    assert data_access.give(border.owner, border.role) == {"more": [], "less": []}, "giving again takes it away"


@needs_pg
@pytest.mark.parametrize("change,word", [
    ("ALTER ROLE {r} SUPERUSER", "superuser"), ("ALTER ROLE {r} CREATEROLE", "may create roles"), ("ALTER ROLE {r} REPLICATION", "copy the whole"),
    ("GRANT pg_read_all_data TO {r}", "member of another role"), ("GRANT CREATE ON SCHEMA public TO {r}", "may create tables"),
    ("CREATE SCHEMA other; CREATE TABLE other.copy_of_labs (x int); GRANT SELECT ON other.copy_of_labs TO {r}", "other.copy_of_labs"),
    ("CREATE VIEW all_users AS SELECT * FROM users; GRANT SELECT ON all_users TO PUBLIC", "all_users"),
    ("ALTER TABLE users OWNER TO {r}", "owns")])
def test_every_way_around_the_wall_is_noticed(border, change, word):
    border.preventvital()
    data_access.give(border.owner, border.role)
    with border.owner.begin() as conn:
        for statement in change.format(r=border.role).split("; "):
            conn.execute(text(statement))
    found = data_access.differences(border.owner, border.role)["more"]
    assert any(word in x for x in found), found
    with border.owner.begin() as conn:
        if "OWNER" in change:
            conn.execute(text("ALTER TABLE users OWNER TO CURRENT_USER"))
        conn.execute(text(f"ALTER ROLE {border.role} NOSUPERUSER NOCREATEROLE NOREPLICATION"))


@needs_pg
def test_a_new_table_is_closed_and_the_commands_say_what_is_wrong(border):
    app = border.preventvital()
    run = app.test_cli_runner()

    def access(*more):
        return run.invoke(args=["preventvital", "medibot-access", "--role", border.role, *more])
    r = access("--check")
    assert r.exit_code == 1 and "MISSING" in r.output
    r = access()
    assert r.exit_code == 0 and "exactly the rights" in r.output and access("--check").exit_code == 0
    with border.owner.begin() as conn:
        conn.execute(text("CREATE TABLE new_health_table (x int)"))
    assert data_access.differences(border.owner, border.role) == {"more": [], "less": []}
    for role, words in (("nobody_here", "has no role"), ("x; DROP TABLE users", "small letters"), (make_url(border.url).username, "uses itself")):
        r = run.invoke(args=["preventvital", "medibot-access", "--role", role])
        assert r.exit_code == 1 and words in r.output, r.output
    # migrate gives them too, and PreventVital starts also when MediBot's role is missing
    with border.owner.begin() as conn:
        conn.execute(text(f"REVOKE ALL ON conversations FROM {border.role}"))
    border.patch.setenv(data_access.SETTING, border.role)
    r = run.invoke(args=["preventvital", "migrate"])
    assert r.exit_code == 0 and "exactly the rights" in r.output
    border.patch.setenv(data_access.SETTING, "nobody_here")
    r = run.invoke(args=["preventvital", "migrate"])
    assert r.exit_code == 0 and "got no rights" in r.output


@needs_pg
def test_medibot_never_changes_the_tables_of_the_common_database(border):
    border.preventvital()
    data_access.give(border.owner, border.role)
    bot = border.medibot(AUTO_MIGRATE=False)
    with border.owner.begin() as conn:
        conn.execute(text("UPDATE alembic_version SET version_num = '0023'"))
    r = bot.test_cli_runner().invoke(args=["medibot", "migrate"])
    assert r.exit_code == 1 and "run PreventVital's `migrate` first" in r.output
    assert not data_access.may_change_tables(create_engine(border.bot_url())) and data_access.may_change_tables(border.owner)


# ------------------------------------------------------------------- the locks work through the wall, and stay closed
@needs_pg
def test_the_stop_and_the_lock_of_the_common_database_reach_medibot(border):
    app = border.preventvital()
    data_access.give(border.owner, border.role)
    c = border.medibot().test_client()
    assert c.get("/api/symptoms").status_code == 200
    with app.app_context(), independent_session() as s:
        s.add(ServiceControl(action="suspended", actor_user_id="synthetic", reason="synthetic stop"))
    assert c.post("/api/chat", json={"message": "hello"}).status_code == 503
    r = c.post("/api/chat", json={"message": CHEST})
    assert r.status_code == 200 and "112" in r.get_data(as_text=True)


@needs_pg
def test_medibot_may_lock_an_older_database_and_never_open_one(border):
    from datetime import timedelta
    app = border.preventvital()
    data_access.give(border.owner, border.role)
    with app.app_context():
        with independent_session() as s:
            s.add(AuditEvent(action="synthetic", outcome="success"))
        with independent_session() as s:
            audit_seal.seal(s, settle=timedelta(seconds=-60))
        with independent_session() as s:
            assert audit_seal.copy_new(s, app.extensions["preventvital"].cfg) == 1
    with border.owner.begin() as conn:
        conn.execute(text("DELETE FROM audit_seals"))           # as if an older copy of the database was put back
    c = border.medibot().test_client()
    assert c.get("/api/symptoms").status_code == 503 and c.get("/api/symptoms").get_json()["code"] == recovery.CODE
    with app.app_context(), independent_session() as s:
        assert recovery.open_lock(s).source == "detected"


@needs_pg
def test_a_release_is_seen_through_the_wall_and_an_unreadable_one_counts_as_closed(border, monkeypatch):
    """Positive control with SYNTHETIC approvals: the rights are enough to see an approval, and without them nothing is shown."""
    from tests.production import production_app
    for k, v in {**ENV, "PREVENTVITAL_DATABASE_URL": border.url, "PREVENTVITAL_LAB_STORAGE_DIR": str(border.tmp / "files"),
                 "PREVENTVITAL_KNOWLEDGE_DIR": str(border.tmp / "index"), "PREVENTVITAL_EMBEDDING_BACKEND": "hashing"}.items():
        monkeypatch.setenv(k, v)
    owner = production_app(border.tmp / "unused.db")
    with owner.app_context(), transaction() as s:
        assert get_service().import_medibot(s, DEFAULT_KB_PATH)["created"] == 78
        sync_claims(s, records=[])
    world = World(owner)
    data_access.give(border.owner, border.role)
    c = border.medibot(env="production").test_client()

    def asthma():
        return c.post("/api/chat", json={"message": "What is asthma?"}, **HTTPS).get_json()["response"]["type"]
    assert asthma() == "content_withheld"
    world.approve(ASTHMA)
    world.open_gates("medibot_general_chat")
    assert asthma() == "condition"
    for table in ("review_decisions", "knowledge_chunks", "release_gate_decisions"):
        with border.owner.begin() as conn:
            conn.execute(text(f"REVOKE ALL ON {table} FROM {border.role}"))
        c = border.medibot(env="production").test_client()
        assert asthma() == "content_withheld", table
        data_access.give(border.owner, border.role)
    c = border.medibot(env="production").test_client()
    assert asthma() == "condition"


# ----------------------------------------------------------------------------------- the exercise: loss and restore
@needs_pg
def test_after_a_restore_deleted_chats_stay_deleted_and_the_wall_stands_again(border, backup_key, monkeypatch):  # noqa: F811
    """R5: both applications, one backup. After it one chat and one account are deleted, then the database is lost."""
    app = border.preventvital()
    data_access.give(border.owner, border.role)
    person = Api(app)
    person.register("deletes.later@example.test")
    bot = border.medibot()
    keeps, deletes = bot.test_client(), bot.test_client()
    number = {}
    for who, c in (("keeps", keeps), ("deletes", deletes)):
        c.post("/api/settings", json={"persist": True})
        c.post("/api/chat", json={"message": f"{who} these words"})
        number[who] = c.get("/api/conversations").get_json()["conversations"][0]["id"]
    bundle = backup.create_backup(border.url, str(border.tmp / "labs"), str(border.tmp / "b"))
    assert deletes.delete(f"/api/conversations/{number['deletes']}").status_code == 200
    assert app.test_cli_runner().invoke(args=["preventvital", "maintenance"]).exit_code == 0        # the list is complete until now

    target = border.new_db()
    border.more = [target]
    monkeypatch.setenv(data_access.SETTING, border.role)
    out = backup.restore_backup(str(bundle), target, str(border.tmp / "restored"), erasure_ledger=str(border.safe / ".erased-accounts"))
    assert out["status"] == "ok" and out["locked"] and out["medibot_access"] == "given", out
    restored = create_engine(target)

    def chats():
        with restored.connect() as conn:
            return set(conn.execute(text("SELECT id FROM conversations")).scalars())
    assert chats() == set(number.values()), "the backup still holds the deleted one"
    again = border.medibot(border.bot_url(target))
    r = again.test_client().get("/api/conversations")
    assert r.status_code == 503 and r.get_json()["code"] == recovery.CODE, "MediBot stays closed too until the recovery ends"
    r = again.test_client().post("/api/chat", json={"message": CHEST})
    assert r.status_code == 200 and "112" in r.get_data(as_text=True)

    pv = border.preventvital(target)
    counts = finish(pv)
    assert counts["conversations_deleted_again_after_restore"] == 1 and chats() == {number["keeps"]}
    assert again.test_cli_runner().invoke(args=["medibot", "maintenance"]).exit_code == 0 and chats() == {number["keeps"]}
    assert data_access.differences(restored, border.role) == {"more": [], "less": []}
    bot2 = create_engine(border.bot_url(target))
    with bot2.connect() as conn, pytest.raises(ProgrammingError, match="permission denied"):
        conn.execute(text("SELECT email FROM users"))
    bot2.dispose()
    restored.dispose()


@needs_pg
def test_without_the_setting_a_restore_leaves_medibot_closed_and_says_nothing_wrong(border, backup_key, monkeypatch):  # noqa: F811
    border.preventvital()
    data_access.give(border.owner, border.role)
    bundle, target = backup.create_backup(border.url, None, str(border.tmp / "b")), border.new_db()
    monkeypatch.delenv(data_access.SETTING, raising=False)
    out = backup.restore_backup(str(bundle), target, str(border.tmp / "r"))
    assert out["status"] == "ok" and "medibot_access" not in out
    e = create_engine(target)
    found = data_access.differences(e, border.role)
    assert found["more"] == [] and "SELECT on conversations" in found["less"], "a bundle carries no rights"
    e.dispose()
    border.patch.setenv(data_access.SETTING, "nobody_here")
    out = backup.restore_backup(str(bundle), border.new_db(), str(border.tmp / "r2"))
    assert out["status"] == "ok" and out["medibot_access"].startswith("not given"), "the restore itself is good"
