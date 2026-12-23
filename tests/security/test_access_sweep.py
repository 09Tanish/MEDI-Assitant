"""Phase 24 (SEC-02): every API route, not a chosen few. A new route is covered the day it is added."""
from __future__ import annotations

import re

from sqlalchemy import select

from preventvital.models import Base
from tests.integration.test_key_rotation import _seed_every_kind_of_record

# Readable without an account on purpose. Each holds general information or public status, never a person's data.
PUBLIC = {
    "GET /assurance/dashboard", "GET /assurance/registry", "GET /assurance/release-status", "GET /auth/csrf",
    "GET /auth/me", "POST /auth/login", "POST /auth/logout", "POST /auth/password/reset",
    "POST /auth/password/reset-request", "POST /auth/register", "POST /auth/register/confirm", "GET /cardio/models", "GET /consents/purposes",
    "GET /experience/body-systems", "GET /experience/body-systems/<system_id>", "GET /health/catalogue",
    "POST /knowledge/ask", "GET /knowledge/categories", "GET /knowledge/chunks/<chunk_id>", "GET /knowledge/health",
    "GET /knowledge/ready", "GET /knowledge/sources", "GET /knowledge/sources/<path:doc_key>",
    "GET /knowledge/topics", "GET /knowledge/topics/<condition_id>", "GET /programs",
}


def _routes(app):
    for rule in app.url_map.iter_rules():
        if str(rule).startswith("/api/v1/"):
            for m in sorted(rule.methods - {"HEAD", "OPTIONS"}):
                yield m, str(rule)


def _fill(rule: str, value: str) -> str:
    return re.sub(r"<(\w+:)?\w+>", lambda x: "1" if x.group(1) == "int:" else value, rule)


def test_every_route_needs_an_account_unless_listed_as_public(app, new_api):
    open_routes, seen = set(), set()
    for method, rule in _routes(app):
        name = f"{method} {rule.removeprefix('/api/v1')}"
        seen.add(name)
        code = new_api()._call(method, _fill(rule, "0" * 32), json=None if method == "GET" else {}).status_code
        if code != 401:
            open_routes.add(name)
    assert open_routes - PUBLIC == set(), "routes that answer without signing in"
    assert PUBLIC - seen == set(), "stale entries in PUBLIC"


def test_every_admin_route_refuses_a_patient(app, api):
    api.register()
    for method, rule in _routes(app):
        if rule.startswith("/api/v1/admin/"):
            resp = api._call(method, _fill(rule, "0" * 32), json=None if method == "GET" else {})
            assert resp.status_code == 403, (method, rule, resp.status_code)


def test_state_changes_need_the_csrf_token(app, api):
    api.register()
    for method, rule in _routes(app):
        if method != "GET":
            resp = api._call(method, _fill(rule, "0" * 32), json={}, csrf=False)
            assert resp.status_code == 403 and resp.get_json()["code"] == "csrf_failed", (method, rule)


def test_another_persons_ids_never_work_on_any_route(app, api, new_api, db_session):
    _seed_every_kind_of_record(api)
    assert api.grant("care_planning").status_code == 201
    assert api.post("/api/v1/experience/care", {"kind": "question", "title": "Synthetic"}).status_code == 201
    victim = api.get("/api/v1/auth/me").get_json()["user"]["id"]
    ids: dict[str, str] = {}
    for table in Base.metadata.sorted_tables:
        if "user_id" in table.c and "id" in table.c:
            row = db_session.execute(select(table.c.id).where(table.c.user_id == victim).limit(1)).first()
            if row:
                ids[table.name] = str(row[0])
    assert {"lab_reports", "lab_observations", "care_items", "health_observations"} & set(ids), ids
    assert len(ids) >= 8, ids

    other = new_api()
    other.register()
    for p in ("health_data_storage", "lab_report_processing", "health_tracking", "medical_history_storage",
              "personalized_ai", "conversation_memory", "care_planning"):
        other.grant(p)
    checked = 0
    for method, rule in _routes(app):
        owned = re.findall(r"<(?!int:|path:)(\w+)>", rule)
        if "/admin/" in rule or f"{method} {rule.removeprefix('/api/v1')}" in PUBLIC or not owned:
            continue
        for value in ids.values():
            resp = other._call(method, _fill(rule, value), json=None if method == "GET" else {})
            body = resp.get_data(as_text=True)
            checked += 1
            assert resp.status_code >= 400 or _is_empty(resp), (method, rule, resp.status_code, body[:200])
            assert resp.status_code < 500, (method, rule)
    assert checked > 200


def _is_empty(resp) -> bool:
    """A route keyed by a test or purpose name, not by a record id, may answer with nothing in it."""
    body = resp.get_json(silent=True) or {}
    return not any(isinstance(v, list) and v for v in body.values())
