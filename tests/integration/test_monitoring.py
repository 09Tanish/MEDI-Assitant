"""Metrics, the watcher and alert delivery to a local receiver (audit package 6, AUD-07-004). Synthetic data only."""
from __future__ import annotations

import importlib.util
import json
import sys
import threading
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app import create_app
from preventvital.core import audit, audit_seal
from preventvital.core.db import independent_session, utcnow
from preventvital.core.models import AuditSeal
from preventvital.operations import maintenance, security_monitor

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("pv_watch", ROOT / "deploy" / "watch.py")
watch = importlib.util.module_from_spec(_spec)
sys.modules["pv_watch"] = watch
_spec.loader.exec_module(watch)

TOKEN = "synthetic-metrics-token-for-tests-00001"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("PREVENTVITAL_METRICS_TOKEN", TOKEN)
    monkeypatch.setenv("PREVENTVITAL_SAFEKEEPING_DIR", str(tmp_path))
    return create_app(db_path=str(tmp_path / "pv.db"), env="testing")


# --------------------------------------------------------------------------- metrics
def test_metrics_need_the_token(app, tmp_path, monkeypatch):
    c = app.test_client()
    assert c.get("/api/metrics").status_code == 404
    assert c.get("/api/metrics", headers={"Authorization": "Bearer wrong"}).status_code == 404
    assert c.get("/api/metrics", headers=AUTH).status_code == 200
    monkeypatch.delenv("PREVENTVITAL_METRICS_TOKEN")
    off = create_app(db_path=str(tmp_path / "pv.db"), env="testing").test_client()
    assert off.get("/api/metrics", headers=AUTH).status_code == 404


def test_metrics_show_work_and_no_person(app):
    c = app.test_client()
    secret = "SYNTHETIC-QUESTION"
    conv = c.post("/api/chat", json={"message": f"{secret} headache"}).get_json()["conversation"]["id"]
    c.get(f"/api/conversations/{conv}")
    c.get(f"/api/{secret}?q={secret}")
    c.post("/api/v1/auth/login", json={"email": "synthetic.person@example.test", "password": secret})
    body = c.get("/api/metrics", headers=AUTH).get_data(as_text=True)
    assert 'route="/api/chat",method="POST",status="2xx",le="+Inf"} 1' in body
    assert 'route="/api/conversations/<conv_id>"' in body and 'route="unmatched"' in body
    for name in ("process_cpu_seconds_total", "process_resident_memory_bytes", "database_up 1", "database_seconds",
                 "requests_active 1", 'report_queue{state="queued"} 0', "chat_storage_degraded 0"):
        assert f"preventvital_{name}" in body, name
    with c.session_transaction() as cookie:
        assert cookie["sid"] not in body
    assert conv not in body and secret not in body and "synthetic.person" not in body and "127.0.0.1" not in body


def test_metrics_answer_while_the_database_is_lost(app, monkeypatch):
    def lost(*_a, **_k):
        raise OperationalError("synthetic", {}, Exception("refused"))
    db = app.extensions["preventvital"].db
    monkeypatch.setattr(type(db.engine), "connect", lost)
    r = app.test_client().get("/api/metrics", headers=AUTH)
    assert r.status_code == 200 and "preventvital_database_up 0" in r.get_data(as_text=True)


# --------------------------------------------------------------------------- the watcher
class Server:
    """A local HTTP server: the service being watched, or the receiver of alerts."""

    def __init__(self, handler):
        outer = self
        self.got, self.port = [], 0

        class H(BaseHTTPRequestHandler):
            def _do(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n).decode()
                outer.got.append((self.path, dict(self.headers), body))
                status, out = handler(self.path)
                self.send_response(status)
                self.end_headers()
                self.wfile.write(out.encode())
            do_GET = do_POST = _do

            def log_message(self, *a):
                pass
        self._handler = H
        self.start()

    def start(self):
        HTTPServer.allow_reuse_address = True
        self.srv = HTTPServer(("127.0.0.1", self.port), self._handler)
        self.port = self.srv.server_port
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()

    def stop(self):
        self.srv.shutdown()
        self.srv.server_close()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}"


@pytest.fixture
def receiver():
    r = Server(lambda path: (200, "ok"))
    yield r
    r.stop()


def alerts(receiver):
    return [json.loads(b) for _p, _h, b in receiver.got]


def bucket(route, status, le, n):
    return f'preventvital_request_seconds_bucket{{route="{route}",method="GET",status="{status}",le="{le}"}} {n}\n'


def test_an_outage_is_reported_and_its_end_as_well(receiver):
    service = Server(lambda path: (200, "{}"))
    t = [1_800_000_000.0]
    w = watch.Watcher([service.url], watch.delivery([watch.webhook(receiver.url, "synthetic-token")]), clock=lambda: t[0])
    w.round()
    service.stop()
    w.round()
    assert receiver.got == []                       # one lost answer wakes nobody
    w.round()
    w.round()
    assert [a["status"] for a in alerts(receiver)] == ["firing"]
    first = alerts(receiver)[0]
    assert first["code"] == "unreachable" and first["instance"] == service.url and "does not answer" in first["text"]
    assert receiver.got[0][1]["Authorization"] == "Bearer synthetic-token"
    t[0] += watch.REPEAT + 1
    w.round()                                       # still down hours later: a reminder
    service.start()
    w.round()
    w.round()
    w.round()
    assert [a["status"] for a in alerts(receiver)] == ["firing", "firing", "resolved"]
    service.stop()


def test_an_undelivered_alert_is_sent_later(receiver):
    receiver.stop()
    w = watch.Watcher(["http://127.0.0.1:9"], watch.delivery([watch.webhook(receiver.url, None)]))
    w.round()
    w.round()
    receiver.start()
    w.round()
    assert [a["code"] for a in alerts(receiver)] == ["unreachable"]


def test_reasons_errors_slow_answers_and_application_alerts(receiver):
    state = {"ready": (503, json.dumps({"checks": {"database": {"status": "error", "code": "database_unreachable"},
                                                   "x": {"code": "<b>not a word</b>"}}})), "metrics": ""}
    service = Server(lambda path: state["ready"] if path == "/api/ready" else (200, state["metrics"]))
    w = watch.Watcher([service.url], watch.delivery([watch.webhook(receiver.url, None)]), token=TOKEN)
    for i in range(3):
        n = 100 * i
        state["metrics"] = ('preventvital_alert{code="worker_stopped",severity="error"} 1\n'
                            + bucket("/a", "2xx", "2.5", n // 2) + bucket("/a", "2xx", "+Inf", n)
                            + bucket("/b", "5xx", "2.5", n) + bucket("/b", "5xx", "+Inf", n)
                            + bucket("/api/v1/labs/reports", "2xx", "+Inf", n))
        w.round()
    got = {a["code"]: a for a in alerts(receiver)}
    assert set(got) == {"not_ready", "worker_stopped", "many_errors", "slow_answers"}
    assert got["not_ready"]["text"].count("database_unreachable") == 1 and "<b>" not in str(got)
    assert got["worker_stopped"]["instance"] is None            # once for the installation, not once per instance
    service.stop()


def test_the_token_never_follows_a_redirect(receiver):
    class Elsewhere(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(308)
            self.send_header("Location", receiver.url + "/stolen")
            self.end_headers()

        def log_message(self, *a):
            pass
    srv = HTTPServer(("127.0.0.1", 0), Elsewhere)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    assert watch.get(f"http://127.0.0.1:{srv.server_port}/api/metrics", TOKEN)[0] == 308 and receiver.got == []
    srv.shutdown()
    srv.server_close()


def test_a_restarted_process_is_not_mistaken_for_errors(receiver):
    service = Server(lambda path: (200, bucket("/b", "5xx", "+Inf", next(numbers))))
    numbers = iter([50, 50, 0, 0, 0, 0])
    w = watch.Watcher([service.url], watch.delivery([watch.webhook(receiver.url, None)]), token=TOKEN)
    for _ in range(3):
        w.look(service.url)
    service.stop()
    assert alerts(receiver) == []


def test_the_test_alert_and_its_exit_code(receiver, monkeypatch):
    monkeypatch.setenv("PREVENTVITAL_ALERT_WEBHOOK_URL", receiver.url)
    assert watch.main(["--test"]) == 0 and alerts(receiver)[0]["code"] == "test"
    monkeypatch.setenv("PREVENTVITAL_ALERT_WEBHOOK_URL", "http://127.0.0.1:9")
    assert watch.main(["--test"]) == 1
    monkeypatch.delenv("PREVENTVITAL_ALERT_WEBHOOK_URL")
    assert watch.main(["--test"]) == 1                          # nobody would be reached


def test_alerts_by_mail(monkeypatch):
    sent = []

    class Smtp:
        def __init__(self, host, port, timeout):
            sent.append((host, port))

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def send_message(self, msg):
            sent.append(msg)
    monkeypatch.setattr(watch.smtplib, "SMTP", Smtp)
    send = watch.mail("duty@example.test", {"PREVENTVITAL_SMTP_HOST": "127.0.0.1", "PREVENTVITAL_SMTP_FROM": "pv@example.test",
                                            "PREVENTVITAL_SMTP_SECURITY": "local"})
    assert watch.delivery([send])(watch.message("test", "info", "Hello.", "firing", "", 0, 0))
    assert sent[1]["To"] == "duty@example.test" and "Hello." in sent[1].get_content()


def test_the_real_application_and_the_watcher_understand_each_other(app, receiver):
    """The watcher reads what /api/metrics really writes."""
    c = app.test_client()
    with app.app_context(), independent_session() as s:
        s.execute(text("SELECT 1"))
    for _ in range(4):
        c.get("/api/health")
    seen = watch.traffic(c.get("/api/metrics", headers=AUTH).get_data(as_text=True))
    assert seen["all"] >= 4 and seen["errors"] == 0 and seen["fast"] == seen["timed"]
    assert ("maintenance_overdue", "warning") in watch._ALERT.findall(
        c.get("/api/metrics", headers=AUTH).get_data(as_text=True))


# --------------------------------------------------------------------------- alerts of the application
def test_a_waiting_report_without_a_worker_is_noticed_in_minutes(app, tmp_path):
    from preventvital.labs.models import LabExtractionJob
    from tests.foundation.conftest import Api
    from tests.labs.conftest import consented, sample, upload
    api = Api(app)
    consented(api)
    rid = upload(api, sample("report_text_basic")[0]).get_json()["report"]["id"]
    ext = app.extensions["preventvital"]
    with ext.db.session_factory.begin() as s:
        s.query(LabExtractionJob).filter_by(report_id=rid).update(
            {"status": "queued", "created_at": utcnow() - timedelta(minutes=3)})
    with app.app_context(), ext.db.session_factory() as s:
        assert "worker_stopped" in {a["code"] for a in security_monitor.status(s, ext)["alerts"]}


@pytest.mark.parametrize("change, code", [
    ("UPDATE audit_seals SET digest = 'rebuilt' WHERE id = 1", "audit_seals_differ"),
    ("DELETE FROM audit_seals", "audit_seals_differ")])
def test_seals_changed_in_the_database_differ_from_their_copies(app, change, code):
    ext = app.extensions["preventvital"]
    with app.app_context():
        audit.record("ops.maintenance")
        with independent_session() as s:
            audit_seal.seal(s, settle=timedelta(seconds=-1))
        maintenance.run()
        with independent_session() as s:
            assert s.query(AuditSeal).count() == 1
            assert security_monitor.status(s, ext)["audit_seal_copies"] == "ok"
        with independent_session() as s:
            s.execute(text(change))
        with independent_session() as s:
            assert code in {a["code"] for a in security_monitor.status(s, ext)["alerts"]}


def test_unreadable_seal_copies_are_reported(app, tmp_path):
    (tmp_path / audit_seal.COPIES).write_text("damaged\n")
    ext = app.extensions["preventvital"]
    with app.app_context(), independent_session() as s:
        assert "audit_seal_copies" in {a["code"] for a in security_monitor.status(s, ext)["alerts"]}
