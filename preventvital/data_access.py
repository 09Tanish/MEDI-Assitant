"""
MediBot's own database role (SEP-4): what it may do is written in governance/database_access.json, and the database refuses
everything else. PreventVital's role owns the tables and gives the rights; MediBot cannot give itself any.

* `give(engine, role)` takes everything from the role and gives exactly the list, in one transaction.
* `differences(engine)` compares what a role really has with the list, in every schema. MediBot asks this about itself: with
  more than the list it does not start in production, with less it is not ready.

SQLite has no roles. There each application has its own file, and MediBot in production refuses a file that holds accounts.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache

from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection, Engine

from .config import BASE_DIR
from .core.db import only_one

PATH = BASE_DIR / "governance" / "database_access.json"
SETTING = "PREVENTVITAL_MEDIBOT_DATABASE_ROLE"
ROLE = re.compile(r"[a-z_][a-z0-9_]{0,62}")
WHOLE = ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER")


class DataAccessError(RuntimeError):
    pass


@lru_cache(maxsize=1)
def rights() -> dict[str, dict]:
    return json.loads(PATH.read_text(encoding="utf-8"))["medibot"]


# --------------------------------------------------------------------------------------------------------- giving
def give(engine: Engine, role: str) -> dict[str, list[str]]:
    """Safe to repeat. Returns what is still different afterwards; both lists are normally empty."""
    if engine.dialect.name != "postgresql":
        raise DataAccessError("only PostgreSQL has roles. With SQLite each application has its own file")
    if not ROLE.fullmatch(role):
        raise DataAccessError("the name of the role may hold small letters, digits and _ only")
    with only_one(engine, "data-access", wait=True), engine.begin() as conn:
        if conn.scalar(text("SELECT 1 FROM pg_roles WHERE rolname = :r"), {"r": role}) is None:
            raise DataAccessError(f"the database has no role {role}. Create it first: CREATE ROLE {role} LOGIN PASSWORD '...'")
        if role == conn.scalar(text("SELECT current_user")):
            raise DataAccessError("this is the role that PreventVital uses itself. MediBot needs another one")
        schema = conn.scalar(text("SELECT current_schema()"))
        missing = sorted(set(rights()) - set(inspect(conn).get_table_names(schema=schema)))
        if missing:
            raise DataAccessError(f"the database is not migrated yet: no table {', '.join(missing)}")
        for statement in _statements(conn, schema, role):
            conn.execute(text(statement))
    return differences(engine, role)


def _statements(conn: Connection, schema: str, role: str) -> list[str]:
    """Names come from the list of the program, the catalogue of the database and a role checked above; all are quoted."""
    quote = conn.dialect.identifier_preparer.quote_identifier
    who, where = quote(role), quote(schema)
    out = [f"REVOKE ALL ON ALL {kind} IN SCHEMA {where} FROM {who}" for kind in ("TABLES", "SEQUENCES")]
    out += [f"REVOKE ALL ON SCHEMA {where} FROM {who}", f"GRANT USAGE ON SCHEMA {where} TO {who}"]
    for table, r in rights().items():
        name = f"{where}.{quote(table)}"
        if r["rights"]:
            out.append(f"GRANT {', '.join(r['rights'])} ON {name} TO {who}")
        if r.get("read"):
            out.append(f"GRANT SELECT ({', '.join(quote(c) for c in r['read'])}) ON {name} TO {who}")
        if r.get("number"):
            number = conn.scalar(text("SELECT pg_get_serial_sequence(:t, :c)"), {"t": name, "c": r["number"]})
            out.append(f"GRANT USAGE ON SEQUENCE {number} TO {who}")
    return out


# ------------------------------------------------------------------------------------------------------- comparing
# Tables, views and foreign tables of every schema, without those that belong to an extension of the server.
_TABLES = """
SELECT n.nspname, c.relname, {whole}, {columns}, n.nspname = current_schema() AS here
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE c.relkind IN ('r','p','v','m','f') AND n.nspname <> 'information_schema' AND n.nspname !~ '^pg_'
  AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid = 'pg_class'::regclass AND d.objid = c.oid AND d.deptype = 'e')
""".format(whole=", ".join(f"has_table_privilege(:r, c.oid, '{p}') AS {p.lower()}_" for p in WHOLE),
           columns=", ".join(
               f"ARRAY(SELECT a.attname::text FROM pg_attribute a WHERE a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped "
               f"AND has_column_privilege(:r, c.oid, a.attnum, '{p}')) AS {p.lower()}_columns" for p in ("SELECT", "INSERT", "UPDATE")))
_ROLE = """
SELECT r.rolsuper, r.rolcreaterole, r.rolreplication, r.rolbypassrls,
  EXISTS (SELECT 1 FROM pg_auth_members m WHERE m.member = r.oid) AS member,
  EXISTS (SELECT 1 FROM pg_database d WHERE d.datname = current_database() AND d.datdba = r.oid)
  OR EXISTS (SELECT 1 FROM pg_class c WHERE c.relowner = r.oid) AS owner,
  has_schema_privilege(r.rolname, current_schema(), 'CREATE') AS creates
FROM pg_roles r WHERE r.rolname = :r
"""
_ATTRIBUTES = {"rolsuper": "is a superuser", "rolcreaterole": "may create roles", "rolreplication": "may copy the whole server",
               "rolbypassrls": "ignores rules for rows", "member": "is a member of another role", "owner": "owns the database or a table",
               "creates": "may create tables"}


def differences(engine: Engine, role: str | None = None) -> dict[str, list[str]]:
    """{"more": [...], "less": [...]} against the list, for `role` or for the role of this connection. PostgreSQL only."""
    more, less = [], []
    with engine.connect() as conn:
        role = role or conn.scalar(text("SELECT current_user"))
        row = conn.execute(text(_ROLE), {"r": role}).mappings().first()
        if row is None:
            raise DataAccessError(f"the database has no role {role}")
        more += [f"the role {what}" for key, what in _ATTRIBUTES.items() if row[key]]
        seen = set()
        for t in conn.execute(text(_TABLES), {"r": role}).mappings():      # nosec B608 - built from constants above
            want = rights().get(t["relname"], {"rights": []}) if t["here"] else {"rights": []}
            name = t["relname"] if t["here"] else f"{t['nspname']}.{t['relname']}"
            if t["here"]:
                seen.add(name)
            for p in WHOLE:
                has, wanted = t[p.lower() + "_"], p in want["rights"]
                if has and not wanted:
                    more.append(f"{p} on {name}")
                elif wanted and not has:
                    less.append(f"{p} on {name}")
                if p in ("SELECT", "INSERT", "UPDATE") and not has and not wanted:
                    columns, named = set(t[p.lower() + "_columns"]), set(want.get("read", ())) if p == "SELECT" else set()
                    more += [f"{p} on {name}.{c}" for c in sorted(columns - named)]
                    less += [f"{p} on {name}.{c}" for c in sorted(named - columns)]
        less += [f"the table {name}" for name in sorted(set(rights()) - seen)]
    return {"more": more, "less": less}


def own_problem(engine: Engine) -> tuple[str, str] | None:
    """What is wrong with the access of the server that asks (MediBot alone): (code, explanation), else None."""
    if engine.dialect.name != "postgresql":
        with engine.connect() as conn:
            if inspect(conn).has_table("users") and conn.execute(text("SELECT 1 FROM users LIMIT 1")).first():
                return "database_access_too_wide", "this database file holds the accounts of PreventVital. Give MediBot its own file"
        return None
    found = differences(engine)
    if found["more"]:
        return "database_access_too_wide", f"MediBot's database role has {len(found['more'])} right(s) it must not have " \
                                           f"({'; '.join(found['more'][:3])})"
    if found["less"]:
        return "database_access_incomplete", f"MediBot's database role lacks {len(found['less'])} right(s) " \
                                             f"({'; '.join(found['less'][:3])})"
    return None


def may_change_tables(engine: Engine) -> bool:
    """MediBot with its own role cannot migrate: PreventVital's `migrate` does it for the common database."""
    if engine.dialect.name != "postgresql":
        return True
    with engine.connect() as conn:
        owner = conn.scalar(text("SELECT pg_has_role(current_user, c.relowner, 'USAGE') FROM pg_class c "
                                 "WHERE c.oid = to_regclass('alembic_version')"))
        return bool(conn.scalar(text("SELECT has_schema_privilege(current_schema(), 'CREATE')")) if owner is None else owner)
