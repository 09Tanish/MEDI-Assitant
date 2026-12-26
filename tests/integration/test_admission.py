"""Many requests at once do not use up the database connections (Phase 17, DR-04; known limitation 171)."""
from __future__ import annotations

import threading
from collections import Counter

from preventvital.core import admission
from tests.foundation.conftest import Api, app, make_app  # noqa: F401


def _all_at_once(calls):
    out, go = [], threading.Barrier(len(calls))

    def run(call):
        go.wait()
        out.append(call())
    threads = [threading.Thread(target=run, args=(c,)) for c in calls]
    [t.start() for t in threads]
    [t.join() for t in threads]
    return out


def test_thirty_requests_at_once_all_get_an_answer(app):  # noqa: F811
    first = Api(app)
    first.register("many@example.test")
    people = [Api(app) for _ in range(30)]
    for p in people[:4]:
        p.login("many@example.test")
    pool, most = app.extensions["preventvital"].db.engine.pool, [0]

    def call(p):
        r = p.get("/api/v1/auth/me")
        most[0] = max(most[0], pool.checkedout())
        return r.status_code
    assert Counter(_all_at_once([lambda p=p: call(p) for p in people])) == {200: 30}
    assert most[0] <= admission.CONNECTIONS and pool.size() + pool._max_overflow == admission.CONNECTIONS
    assert pool.checkedout() == 0


def test_who_finds_no_place_is_told_so_and_an_emergency_is_still_answered(make_app, monkeypatch, caplog):  # noqa: F811
    monkeypatch.setattr(admission, "PLACES", 1)
    monkeypatch.setattr(admission, "CHAT_PLACES", 1)
    monkeypatch.setattr(admission, "WAIT_SECONDS", 0.05)
    service = make_app()
    inside, leave = threading.Event(), threading.Event()

    @service.before_request
    def _slow():
        from flask import request
        if request.headers.get("X-Slow"):
            inside.set()
            leave.wait(10)

    def chat(headers=None):
        return service.test_client().post("/api/chat", json={"message": "I have crushing chest pain"}, headers=headers)
    for slow in (lambda: service.test_client().get("/api/v1/auth/me", headers={"X-Slow": "1"}), lambda: chat({"X-Slow": "1"})):
        inside.clear()
        leave.clear()
        t = threading.Thread(target=slow)
        t.start()
        assert inside.wait(10)
        r = chat()                          # its own places, and also without one it goes on
        assert r.status_code == 200 and r.get_json()["response"]["type"] == "emergency"
        assert service.test_client().get("/api/health").status_code == 200
        busy = service.test_client().get("/api/v1/auth/me")
        leave.set()
        t.join()
    assert busy.status_code == 200          # a slow chat takes no place from the others
    inside.clear()
    leave.clear()
    t = threading.Thread(target=lambda: service.test_client().get("/api/v1/auth/me", headers={"X-Slow": "1"}))
    t.start()
    assert inside.wait(10)
    busy = service.test_client().get("/api/v1/auth/me")
    leave.set()
    t.join()
    assert busy.status_code == 503 and busy.get_json()["code"] == "busy" and "112" in busy.get_json()["error"]
    said = next(r.getMessage() for r in caplog.records if "no place for" in r.getMessage())
    assert "held by preventvital_api.me " in said and " s at " in said          # the operator sees who was slow, and no data
    assert service.test_client().get("/api/v1/auth/me").status_code == 200      # the place came back


def test_the_demonstration_loads_the_search_before_it_opens_and_opens_also_without_it(app, monkeypatch, capsys):  # noqa: F811
    import app as server
    from preventvital.knowledge import service
    loaded = []
    monkeypatch.setattr(service.KnowledgeService, "warm", lambda self: loaded.append(1))
    server._load_search(app)
    assert loaded == [1]

    def broken(self):
        raise RuntimeError("private detail")
    monkeypatch.setattr(service.KnowledgeService, "warm", broken)
    server._load_search(app)
    said = capsys.readouterr()
    assert "RuntimeError" in said.err and "private detail" not in said.err
