"""The description of the API and the rules that every route follows (audit package 6, AUD-01-010)."""
from __future__ import annotations

import json
import re

import pytest

from tests.health.conftest import api, app, bp, db_session, make_app, new_api, tracked, user  # noqa: F401,F811

from .recorder import contract


def test_every_route_is_described_and_the_types_match():
    assert contract.check() == []


def test_shapes_hold_names_and_types_only():
    s = contract.merge(contract.shape({"name": "Synthetic Person", "n": 1, "x": None}), contract.shape({"name": "B", "n": 1.5}))
    assert "Synthetic" not in json.dumps(s)
    assert contract.schema(s) == {"type": "object", "required": ["n", "name"], "properties": {
        "n": {"type": "number"}, "name": {"type": "string"}, "x": {"type": "null"}}}


def test_identifiers_used_as_names_never_reach_the_description():
    s = contract.schema(contract.shape({"3f0c-11": 1, "9a": 2}))
    assert s == {"type": "object", "additionalProperties": {"type": "integer"}}


@pytest.mark.parametrize("value, problem", [
    ({"a": 1, "b": "x"}, None), ({"a": 1}, "$.b is missing"), ({"a": "1", "b": "x"}, "$.a is string"),
    ({"a": 1, "b": "x", "c": 1}, "$.c is not described")])
def test_a_changed_answer_is_noticed(value, problem):
    found = contract.problems(value, contract.schema(contract.shape({"a": 1, "b": "x"})))
    assert (found == []) if problem is None else found[0].startswith(problem)


def test_a_table_of_counts_may_have_another_name():
    table = contract.schema(contract.shape({"no_source": 1, "retracted": 2}))
    assert contract.problems({"no_source": 1, "retracted": 2, "pending_review": 3}, table) == []
    assert contract.problems({"no_source": 1, "retracted": 2, "name": "x"}, table) == ["$.name is not described"]
    groups = contract.schema(contract.shape({"no_source": {"open": 1, "done": 0}}))
    assert contract.problems({"no_source": {"open": 1, "done": 0}, "retracted": {"open": 2, "done": 1}}, groups) == []
    assert contract.problems({"no_source": {"open": 1, "done": 0}, "x": {"open": 2}}, groups) == ["$.x is not described"]


def test_live_counters_need_no_name_but_every_entry_is_compared():
    """Which counters exist depends on the tests that ran before in the same process (CI, 2026-12-25)."""
    key, places = next(iter(contract.TABLES.items()))
    method, path, status = key.split()
    sch = json.loads(contract.SPEC.read_text())["paths"][path][method.lower()]["responses"][status]["content"]["application/json"]["schema"]
    for name in places[0]:
        sch = sch["properties"][name]
    assert contract.problems({}, sch) == []
    assert contract.problems({"missing_evidence": {"candidate": 1, "confirmed": 0}}, sch) == []
    assert contract.problems({"missing_evidence": {"candidate": 1}}, sch) == ["$.*.confirmed is missing"]
    assert contract.problems({"missing_evidence": {"candidate": "1", "confirmed": 0}}, sch)


def test_a_wrong_method_is_refused_as_json(app):  # noqa: F811
    c = app.test_client()
    for path in ("/api/health", "/api/chat", "/api/v1/auth/login", "/api/v1/labs/reports"):
        r = c.open(path, method="TRACE")
        assert r.status_code == 405 and r.is_json and r.get_json()["error"] and r.headers["Allow"], path
    assert not c.open("/overview", method="PUT").is_json


def test_refusals_have_one_form(app):  # noqa: F811
    """Every route, asked by nobody without a body: a refusal is JSON with `error`. The two readiness reports are no refusals."""
    c, wrong = app.test_client(), []
    for rule in app.url_map.iter_rules():
        if not rule.rule.startswith("/api"):
            continue
        path = re.sub(r"<[^>]+>", "1", rule.rule)
        for m in rule.methods - {"HEAD", "OPTIONS"}:
            r = c.open(path, method=m, headers={"X-Requested-With": "MediBot"})
            if r.status_code >= 400 and not (r.is_json and isinstance(r.get_json().get("error"), str)) and not path.endswith("/ready"):
                wrong.append((m, path, r.status_code))
    assert wrong == []


# ------------------------------------------------------------------ pages for lists that grow
def _readings(user, n):  # noqa: F811
    for i in range(n):
        body = {**bp(sys=110 + i), "measured_at": f"2026-12-{i + 1:02d}T08:30:00+05:30"}
        assert user.post("/api/v1/health/vitals", json=body).status_code == 201


def test_pages_of_a_list(user):  # noqa: F811
    _readings(user, 5)
    whole = user.get("/api/v1/health/vitals").get_json()
    assert len(whole["observations"]) == 5 and "total" not in whole          # unchanged without `page`
    pages = [user.get(f"/api/v1/health/vitals?page={n}&per_page=2").get_json() for n in (1, 2, 3, 4)]
    assert [len(p["observations"]) for p in pages] == [2, 2, 1, 0]
    assert all((p["total"], p["per_page"]) == (5, 2) for p in pages)
    assert [o["id"] for p in pages for o in p["observations"]] == [o["id"] for o in whole["observations"]]


@pytest.mark.parametrize("query", ["page=0", "page=-1", "page=x", "page=1&per_page=0", "page=1&per_page=201", "page=²", "page=1.5",
                                   "page=99999999999999999999"])
def test_a_wrong_page_is_refused(user, query):  # noqa: F811
    r = user.get(f"/api/v1/health/vitals?{query}")
    assert r.status_code == 400 and r.get_json()["code"] == "invalid_field"


def test_pages_hold_only_the_records_of_the_person(user, new_api):  # noqa: F811
    _readings(user, 3)
    other = tracked(new_api())
    assert other.get("/api/v1/health/vitals?page=1").get_json()["total"] == 0


# ------------------------------------------------------------------ the types of the pages (tools/page_contract.py)
def test_every_typed_call_of_a_page_is_compared():
    from tools import page_contract
    text = '''api<{ a: Record<string, string[]>
      f: (x: string) => void }>("GET", `/labs/reports/${id}`) + api("POST", "/x") + <Loader<Obj & { b: number }> path="/admin/y">'''
    assert [(m, p) for m, p, _ in page_contract.calls(text)] == [("GET", "/labs/reports/${id}"), ("GET", "/admin/y")]
    made, wrong = page_contract.pages_file(json.loads(contract.SPEC.read_text()))
    assert wrong == [] and made == page_contract.FILE.read_text()
    typed = sum(len(re.findall(r"\b(?:api|Loader|g|opt)<(?!T>|T,)", f.read_text())) for f in page_contract.SRC.rglob("*.tsx")
                if "test" not in f.parts)
    found = sum(len(page_contract.calls(f.read_text())) for f in page_contract.SRC.rglob("*.tsx") if "test" not in f.parts)
    assert found == typed


def test_a_page_that_asks_for_an_unknown_route_is_noticed():
    from tools import page_contract
    _, wrong = page_contract.pages_file({"paths": {}})
    assert any("is not in the description" in w for w in wrong)
