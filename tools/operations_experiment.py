#!/usr/bin/env python3
"""
Two instances, failure and recovery, alert delivery and capacity on ONE machine (audit package 6: AUD-07-002, -003, -004).

    PREVENTVITAL_TEST_POSTGRES_URL=... PREVENTVITAL_EMERGENCY_MODEL_DIR=... PYTHONPATH=. \
        python tools/operations_experiment.py failures|capacity|both --out result.json [--knowledge corpus.db]

Everything is local and synthetic: PostgreSQL, one or two gunicorn instances behind a small load balancer (below), one or
two report workers, a mailbox, a receiver of alerts, and simulated people. Refuses a database server that is not local.
`--knowledge` copies the public medical texts of an SQLite file into the database, so that searches cost what they cost
with a full library. Nothing here says how a real server behaves: people, balancer and database share the same CPUs.
"""
from __future__ import annotations

import argparse
import http.client
import json
import os
import platform
import random
import re
import secrets
import signal
import subprocess   # nosec B404 - fixed commands
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from collections import Counter, defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import requests
from sqlalchemy import MetaData, create_engine, insert, select, text

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from local_mailbox import Mailbox, mailed_token  # noqa: E402

PASSWORD = "Synthetic-Passw0rd-For-Tests"   # nosec B105
SAMPLES = ROOT / "samples/lab_reports"
TOKEN = secrets.token_urlsafe(32)
WAITING = ("uploaded", "queued", "processing")
QUESTIONS = ["What is asthma?", "How can I lower my blood pressure?", "What does HbA1c measure?", "I have a mild headache",
             "Which foods contain iron?", "How much should an adult walk each week?", "What is cholesterol?",
             "What are the warning signs of a stroke?", "How is anaemia diagnosed?", "hello"]


def pct(xs, q):
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(q * (len(xs) - 1) + 0.5))], 3) if xs else None


def summary(xs):
    return {"n": len(xs), "p50_s": pct(xs, .5), "p95_s": pct(xs, .95), "p99_s": pct(xs, .99), "max_s": pct(xs, 1)}


# --------------------------------------------------------------------------- load balancer
class Balancer:
    """Round robin over the instances that answer. Like common balancers it sends a request to another instance when the
    first one refuses the connection, or when the connection breaks and the request only reads (GET)."""

    def __init__(self, ports: list[int], development: bool = False) -> None:
        self.ports, self.up, self.n, self.stopped, self.moved = ports, set(ports), 0, False, 0
        self.development = development
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def _do(self):
                outer.forward(self)
            do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _do

            def log_message(self, *a):
                pass

        class Server(ThreadingHTTPServer):
            daemon_threads = True
            request_queue_size = 256
        self.server = Server(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        threading.Thread(target=self._check, daemon=True).start()

    def _check(self):
        while not self.stopped:
            for port in self.ports:
                try:
                    ok = requests.get(f"http://127.0.0.1:{port}/api/ready", timeout=2, headers={"X-Forwarded-Proto": "https"}).ok
                except requests.RequestException:
                    ok = False
                (self.up.add if ok else self.up.discard)(port)
            time.sleep(1)

    def forward(self, h: BaseHTTPRequestHandler) -> None:
        body = h.rfile.read(int(h.headers.get("Content-Length") or 0))
        headers = {k: v for k, v in h.headers.items() if k.lower() not in ("connection", "host")}
        headers |= {"Host": "localhost", "X-Forwarded-Proto": "https", "Connection": "close"}
        source = None
        if self.development:        # such a server refuses forwarded requests (local_only.py): one local address per person instead
            person = headers.pop("X-Forwarded-For", "10.0.0.1")
            source = ("127" + person[person.index("."):], 0)
        self.n += 1
        ports = [p for p in self.ports if p in self.up] or list(self.ports)
        ports = ports[self.n % len(ports):] + ports[:self.n % len(ports)]
        for port in ports:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=60, source_address=source)
            try:
                try:
                    conn.connect()
                except OSError:
                    self.up.discard(port)
                    self.moved += 1
                    continue
                try:
                    conn.request(h.command, h.path, body, headers)
                    r = conn.getresponse()
                    data = r.read()
                except (OSError, http.client.HTTPException):
                    self.up.discard(port)
                    if h.command == "GET":
                        self.moved += 1
                        continue
                    break
                h.send_response_only(r.status)
                for k, v in r.getheaders():
                    if k.lower() not in ("connection", "transfer-encoding", "content-length", "content-encoding"):
                        h.send_header(k, v)
                h.send_header("Content-Length", str(len(data)))
                h.send_header("X-Served-By", str(port))
                h.end_headers()
                h.wfile.write(data)
                return
            finally:
                conn.close()
        h.send_response_only(502)
        h.send_header("Content-Length", "0")
        h.end_headers()

    def close(self):
        self.stopped = True
        self.server.shutdown()
        self.server.server_close()


class Receiver:
    """The person on duty: a local web address that keeps every alert with its time of arrival."""

    def __init__(self) -> None:
        self.got: list[tuple[float, dict]] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                outer.got.append((time.monotonic(), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.send_response(200)
                self.end_headers()

            def log_message(self, *a):
                pass
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def wait(self, code: str, status: str, since: float, timeout: float = 60) -> float | None:
        while time.monotonic() - since < timeout:
            for t, a in list(self.got):
                if t >= since and a["code"] == code and a["status"] == status:
                    return round(t - since, 1)
            time.sleep(0.1)
        return None


# --------------------------------------------------------------------------- installation
class Installation:
    def __init__(self, url: str, tmp: Path, environment: str, watch_seconds: float = 5) -> None:
        self.tmp, self.url, self.procs = tmp, url, {}
        self.mail = str(tmp / "mail")
        os.makedirs(self.mail)
        self.box = Mailbox(directory=self.mail).__enter__()
        self.receiver = Receiver()
        from cryptography.fernet import Fernet
        self.env = {**os.environ, "PYTHONPATH": str(ROOT), "PREVENTVITAL_ENV": environment, "DATABASE_URL": url,
                    "PREVENTVITAL_DATA_KEYS": Fernet.generate_key().decode(), "MEDIBOT_SECRET_KEY": secrets.token_urlsafe(48),
                    "PREVENTVITAL_BACKUP_KEY": Fernet.generate_key().decode(), "PREVENTVITAL_LAB_FILE_STORE": "database",
                    "PREVENTVITAL_SAFEKEEPING_DIR": str(tmp / "safe"), "PREVENTVITAL_KNOWLEDGE_DIR": str(tmp / "k"),
                    "PREVENTVITAL_EMBEDDING_BACKEND": "onnx", "PREVENTVITAL_TRUSTED_PROXY_COUNT": "1",
                    "PREVENTVITAL_LAB_PROCESS_INLINE": "0", "PREVENTVITAL_METRICS_TOKEN": TOKEN,
                    "PREVENTVITAL_PUBLIC_BASE_URL": "https://localhost", "PREVENTVITAL_MAIL_TRANSPORT": "smtp",
                    "PREVENTVITAL_SMTP_HOST": "127.0.0.1", "PREVENTVITAL_SMTP_PORT": str(self.box.port),
                    "PREVENTVITAL_SMTP_SECURITY": "local", "PREVENTVITAL_SMTP_FROM": "no-reply@example.test",
                    "PREVENTVITAL_ALERT_WEBHOOK_URL": self.receiver.url, "PREVENTVITAL_WATCH_SECONDS": str(watch_seconds),
                    "MEDIBOT_DB_PATH": str(tmp / "chat.db"), "PREVENTVITAL_LOG_FORMAT": "json"}
        os.makedirs(tmp / "safe")
        self.log = open(tmp / "servers.log", "ab")
        self.flask = [sys.executable, "-m", "flask", "--app", "app", "preventvital"]
        subprocess.run([*self.flask, "migrate"], env=self.env, cwd=ROOT, check=True, stdout=self.log, stderr=self.log)  # nosec B603

    def start(self, name: str, command: list[str], **env: str) -> subprocess.Popen:
        self.procs[name] = subprocess.Popen(command, env={**self.env, **env}, cwd=ROOT, stdout=self.log, stderr=self.log,  # nosec B603
                                            start_new_session=True)
        return self.procs[name]

    def web(self, port: int) -> float:
        t0 = time.monotonic()
        self.start(f"web{port}", [sys.executable, "-m", "gunicorn", "app:create_app()", "--config", "deploy/gunicorn.conf.py",
                                  "--bind", f"127.0.0.1:{port}"], PORT=str(port))
        while time.monotonic() - t0 < 90:
            try:
                if requests.get(f"http://127.0.0.1:{port}/api/ready", timeout=2, headers={"X-Forwarded-Proto": "https"}).ok:
                    return round(time.monotonic() - t0, 1)
            except requests.RequestException:
                pass
            time.sleep(0.2)
        raise RuntimeError(f"instance {port} did not become ready; see {self.tmp}/servers.log")

    def worker(self, name: str = "worker") -> None:
        self.start(name, [sys.executable, "deploy/supervise.py", "--", *self.flask, "lab-worker", "--hard-deadline"])

    def watch(self, ports: list[int]) -> None:
        self.start("watch", [sys.executable, "deploy/watch.py"],
                   PREVENTVITAL_WATCH_URLS=",".join(f"http://127.0.0.1:{p}" for p in ports))

    def stop(self, name: str, how: int = signal.SIGTERM) -> float:
        p, t0 = self.procs.pop(name), time.monotonic()
        try:
            if how == signal.SIGKILL:       # the whole instance, as when its machine is lost
                kids = Path(f"/proc/{p.pid}/task/{p.pid}/children").read_text().split()
                os.killpg(p.pid, how)
                for kid in kids:            # a supervised program has a process group of its own
                    try:
                        os.killpg(int(kid), how)
                    except ProcessLookupError:
                        pass
            else:
                p.send_signal(how)
            p.wait(40)
        except ProcessLookupError:
            pass
        return round(time.monotonic() - t0, 1)

    def metrics(self, port: int) -> dict[str, float]:
        body = requests.get(f"http://127.0.0.1:{port}/api/metrics", timeout=20,
                            headers={"Authorization": f"Bearer {TOKEN}", "X-Forwarded-Proto": "https"}).text
        return {m[1]: float(m[2]) for m in re.finditer(r"^preventvital_(\w+) ([\d.]+)$", body, re.M)}

    def close(self) -> None:
        for name in list(self.procs):
            self.stop(name)
        self.receiver.server.shutdown()
        self.box.__exit__()
        self.log.close()


# --------------------------------------------------------------------------- people
class Person:
    def __init__(self, base: str, mail: str, n: int, record) -> None:
        self.base, self.mail, self.record, self.s = base, mail, record, requests.Session()
        self.s.trust_env = False
        self.s.headers["X-Forwarded-For"] = f"10.{n >> 16 & 255}.{n >> 8 & 255}.{n & 255}"
        self.conv = self.vita = self.email = None
        self.cookies: dict[str, str] = {}

    def call(self, method: str, path: str, kind: str, **kw) -> requests.Response | None:
        """Cookies are marked `Secure`; the balancer stands where HTTPS would end, so they are carried by hand."""
        headers = {**kw.pop("headers", {}), "Cookie": "; ".join(f"{k}={v}" for k, v in self.cookies.items())}
        t0 = time.perf_counter()
        try:
            r = self.s.request(method, self.base + path, timeout=60, headers=headers, **kw)
        except requests.RequestException:
            self.record(kind, method, 0, time.perf_counter() - t0, None)
            return None
        self.record(kind, method, r.status_code, time.perf_counter() - t0, r.headers.get("X-Served-By"))
        for c in r.cookies:
            self.cookies[c.name] = c.value or ""
        self.s.cookies.clear()
        return r

    def post(self, path: str, kind: str, body: dict | None = None, **kw):
        r = self.call("GET", "/api/v1/auth/csrf", "csrf")
        token = r.json()["csrf_token"] if r is not None and r.ok else ""
        return self.call("POST", path, kind, headers={"X-CSRF-Token": token}, **({"json": body} if body is not None else kw))

    def register(self) -> None:
        self.email = f"person-{secrets.token_hex(6)}@example.test"
        self.post("/api/v1/auth/register", "account", {"email": self.email})
        r = self.post("/api/v1/auth/register/confirm", "account",
                      {"token": mailed_token(self.mail, self.email), "password": PASSWORD})
        assert r is not None and r.ok, r and r.text[:300]
        for p in self.call("GET", "/api/v1/consents/purposes", "read").json()["purposes"]:
            if p["purpose"] in ("health_data_storage", "lab_report_processing", "health_tracking", "personalized_ai", "care_planning",
                                "conversation_memory", "medical_history_storage"):
                self.post("/api/v1/me/consents", "account",
                          {"purpose": p["purpose"], "notice_version": p["notice_version"], "granted": True})

    def upload(self, name: str = "report_text_basic.pdf") -> str | None:
        # A comment after the end of the file makes each upload a different file with the same content.
        data = (SAMPLES / name).read_bytes() + (f"\n%{secrets.token_hex(8)}".encode() if name.endswith("pdf") else b"")
        r = self.post("/api/v1/labs/reports", "upload", files={"file": (name, data)})
        return r.json()["report"]["id"] if r is not None and r.ok else None

    def act(self) -> None:
        """One step of a visit. The weights are assumptions, see docs/operations/CAPACITY.md [SPEC]."""
        x = random.random()   # nosec B311 - simulated behaviour
        if x < .20:
            self.call("GET", random.choice(["/overview", "/labs", "/", "/vita"]), "page")   # nosec B311
        elif x < .55:
            self.call("GET", random.choice(["/api/v1/labs/reports", "/api/v1/labs/observations", "/api/v1/auth/me",   # nosec B311
                                            "/api/v1/health/vitals", "/api/v1/health/trends?kind=blood_pressure", "/api/v1/vital-score",
                                            "/api/v1/programs", "/api/v1/experience/care", "/api/conversations"]), "read")
        elif x < .80:
            r = self.call("POST", "/api/chat", "chat", json={"message": random.choice(QUESTIONS),   # nosec B311
                                                             "conversation_id": self.conv})
            self.conv = r.json()["conversation"]["id"] if r is not None and r.ok else self.conv
        elif x < .92:
            self.post("/api/v1/vita/messages", "vita", {"message": random.choice(QUESTIONS)})   # nosec B311
        else:
            self.post("/api/v1/health/vitals", "write", {
                "kind": "blood_pressure", "unit": "mmHg", "method": "automated_upper_arm",
                "values": {"systolic": random.randint(105, 135), "diastolic": random.randint(65, 85)},   # nosec B311
                "measured_at": (datetime.now(timezone.utc) - timedelta(seconds=random.randint(60, 10**6))).isoformat(),   # nosec
                "context": {"position": "sitting", "arm": "left", "rested_minutes": 5, "setting": "home"}})


class Load:
    """People who act at random times for a while. `rate`: requests started per second by all of them together."""

    def __init__(self, people: list[Person], rate: float) -> None:
        self.rows: list[tuple[float, str, str, int, float, str | None]] = []
        self.people, self.pause, self.flag, self.threads = people, len(people) / rate, threading.Event(), []
        for p in people:
            p.record = lambda *a: self.rows.append((time.monotonic(), *a))

    def __enter__(self):
        self.t0 = time.monotonic()
        for p in self.people:
            t = threading.Thread(target=self._live, args=(p,), daemon=True)
            t.start()
            self.threads.append(t)
        return self

    def _live(self, p: Person) -> None:
        time.sleep(random.random() * self.pause)   # nosec B311
        while not self.flag.is_set():
            p.act()
            time.sleep(random.expovariate(1 / self.pause))   # nosec B311

    def __exit__(self, *a):
        self.flag.set()
        for t in self.threads:
            t.join(70)
        self.seconds = time.monotonic() - self.t0

    def result(self) -> dict:
        kinds = defaultdict(list)
        for _t, kind, _m, _st, d, _by in self.rows:
            kinds[kind].append(d)
        failed = [r for r in self.rows if r[3] == 0 or r[3] >= 500]
        return {"seconds": round(self.seconds, 1), "requests": len(self.rows), "per_second": round(len(self.rows) / self.seconds, 1),
                "all": summary([r[4] for r in self.rows]), "by_kind": {k: summary(v) for k, v in sorted(kinds.items())},
                "status": dict(Counter(str(r[3]) for r in self.rows)), "failed": len(failed),
                "failed_kinds": dict(Counter(f"{r[2]} {r[1]} {r[3]}" for r in failed)),
                "served_by": dict(Counter(r[5] or "none" for r in self.rows))}


def people(inst: Installation, base: str, n: int) -> list[Person]:
    out = [Person(base, inst.mail, i + 1, lambda *a: None) for i in range(n)]
    ts = [threading.Thread(target=p.register) for p in out]
    for i in range(0, n, 4):
        for t in ts[i:i + 4]:
            t.start()
        for t in ts[i:i + 4]:
            t.join()
    return out


# --------------------------------------------------------------------------- failure and recovery
def journey(base: str, mail: str) -> dict:
    """One person whose requests are answered by both instances in turn."""
    served: list[str | None] = []
    p = Person(base, mail, 60_000, lambda kind, m, st, d, by: served.append(by))
    p.register()
    steps = {}
    rid = p.upload()
    t0 = time.monotonic()
    status = None
    while time.monotonic() - t0 < 60 and status in (None, *WAITING):
        status = p.call("GET", f"/api/v1/labs/reports/{rid}", "read").json()["report"]["status"]
        time.sleep(0.3)
    steps["report_read"] = status not in (None, "failed", *WAITING)
    steps["report_status"] = status
    files = [p.call("GET", f"/api/v1/labs/reports/{rid}/file", "read") for _ in range(2)]
    steps["file_from_both"] = len({r.headers["X-Served-By"] for r in files}) == 2 and all(
        r.content.startswith(b"%PDF") for r in files)
    conv = p.call("POST", "/api/chat", "chat", json={"message": "I have a headache"}).json()["conversation"]["id"]
    p.call("POST", "/api/chat", "chat", json={"message": "and fever", "conversation_id": conv})
    seen = [p.call("GET", f"/api/conversations/{conv}", "read") for _ in range(2)]
    steps["conversation_from_both"] = len({r.headers["X-Served-By"] for r in seen}) == 2 and all(
        len(r.json()["messages"]) == 4 for r in seen)
    p.call("DELETE", f"/api/conversations/{conv}", "write")
    steps["deleted_on_both"] = [p.call("GET", f"/api/conversations/{conv}", "read").status_code for _ in range(2)] == [404, 404]
    steps["emergency"] = [p.call("POST", "/api/chat", "chat", json={"message": "crushing chest pain and I cannot breathe"}
                                 ).json()["response"]["intent"] for _ in range(2)] == ["emergency"] * 2
    codes = [p.post("/api/v1/auth/login", "account", {"email": p.email, "password": "wrong-" + PASSWORD}).status_code for _ in range(12)]
    steps["sign_in_limit_is_shared"] = codes[:10] == [401] * 10 and codes[10:] == [429] * 2
    steps["instances_used"] = sorted({x for x in served if x})
    return steps


def say(what: str) -> None:
    print(time.strftime("%H:%M:%S"), what, file=sys.stderr, flush=True)


def failures(url: str, tmp: Path, steps: str = "stop,loss,worker,database") -> dict:
    inst, ports = Installation(url, tmp, "production"), [5081, 5082]
    out: dict = {}
    bal = Balancer(ports)
    try:
        starts = [None, None]
        ts = [threading.Thread(target=lambda i=i, p=p: starts.__setitem__(i, inst.web(p))) for i, p in enumerate(ports)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        inst.worker()
        out["start_seconds"] = starts
        say("journey")
        out["journey"] = journey(bal.url, inst.mail)
        crowd = people(inst, bal.url, 8)
        for p in crowd:
            p.act()
        inst.watch(ports)
        time.sleep(12)                                  # two quiet rounds
        before = len(inst.receiver.got)

        owner = crowd[0]
        rid = None
        engine = create_engine(url.replace("postgresql:", "postgresql+psycopg:", 1))
        if "stop" in steps:
            say("planned stop")
            with Load(crowd, 6) as load:                    # 1. planned stop, as in every update
                time.sleep(6)
                t = time.monotonic()
                took = inst.stop("web5081")
                time.sleep(8)
            out["planned_stop"] = {"instance_ended_after_s": took, "alert_after_s": inst.receiver.wait("unreachable", "firing", t),
                                   **load.result()}
            t = time.monotonic()
            inst.web(5081)
            out["planned_stop"]["all_clear_after_s"] = inst.receiver.wait("unreachable", "resolved", t)

        if "loss" in steps:
            say("lost instance")
            with Load(crowd, 6) as load:                    # 2. an instance is lost without warning
                time.sleep(6)
                t = time.monotonic()
                inst.stop("web5082", signal.SIGKILL)
                time.sleep(8)
            out["lost_instance"] = {"alert_after_s": inst.receiver.wait("unreachable", "firing", t), **load.result()}
            t = time.monotonic()
            out["lost_instance"]["new_instance_ready_after_s"] = inst.web(5082)
            out["lost_instance"]["all_clear_after_s"] = inst.receiver.wait("unreachable", "resolved", t)

        if "worker" in steps:
            say("lost worker")
            inst.stop("worker", signal.SIGKILL)             # 3. the report worker is lost
            rid = owner.upload()
            with engine.begin() as c:                       # two minutes of waiting, without waiting
                c.execute(text("UPDATE lab_extraction_jobs SET created_at = created_at - interval '2 minutes' WHERE status = 'queued'"))
            t = time.monotonic()
            out["lost_worker"] = {"alert_after_s_plus_120": inst.receiver.wait("worker_stopped", "firing", t, 90)}
            inst.worker()
            t, status = time.monotonic(), None
            while time.monotonic() - t < 60 and status in (None, *WAITING):
                status = owner.call("GET", f"/api/v1/labs/reports/{rid}", "read").json()["report"]["status"]
                time.sleep(0.5)
            out["lost_worker"] |= {"report_read_after_restart_s": round(time.monotonic() - t, 1), "report_status": status,
                                   "all_clear_after_s": inst.receiver.wait("worker_stopped", "resolved", t, 90)}

        data = subprocess.run(["psql", url, "-Atc", "SHOW data_directory"], capture_output=True, text=True).stdout.strip()  # nosec
        if "database" in steps and data and os.environ.get("PV_PG_CTL"):        # 4. the database is lost for a while
            ctl = [*os.environ["PV_PG_CTL"].split(), "-D", data]
            say("lost database")
            t = time.monotonic()
            subprocess.run([*ctl, "-m", "immediate", "-w", "stop"], check=True, capture_output=True)  # nosec B603
            time.sleep(1)
            chat = owner.call("POST", "/api/chat", "chat", json={"message": "crushing chest pain and I cannot breathe"})
            lost = {"emergency_answer": chat.status_code == 200 and "112" in chat.text,
                    "emergency_answer_s": round(chat.elapsed.total_seconds(), 1),
                    "signed_in_page_status": owner.call("GET", "/api/v1/labs/reports", "read").status_code,
                    "alert_after_s": inst.receiver.wait("not_ready", "firing", t, 120)}
            opts = os.environ.get("PV_PG_OPTIONS", "")
            subprocess.run([*ctl, "-o", opts, "-l", os.environ.get("PV_PG_LOG", "/dev/null"), "-w", "start"], check=True,  # nosec B603
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            t, ok = time.monotonic(), False
            while time.monotonic() - t < 60 and not ok:
                ok = owner.call("GET", "/api/v1/labs/reports", "read").status_code == 200
                time.sleep(0.2)
            lost |= {"working_again_after_s": round(time.monotonic() - t, 1),
                     "all_clear_after_s": inst.receiver.wait("not_ready", "resolved", t, 90)}
            out["lost_database"] = lost
        engine.dispose()
        found = [a for _t, a in inst.receiver.got]
        out["alerts"] = {"during_quiet_time": before, "codes": dict(Counter(f"{a['code']} {a['status']}" for a in found))}
        private = [p.email for p in crowd] + ["example.test"] + ([rid] if rid else [])
        out["alerts"]["private_data_found"] = any(x in json.dumps(found) for x in private)
        inst.log.flush()
        log = (tmp / "servers.log").read_text(errors="replace")
        out["log_check"] = {"lines": log.count("\n"), "private_data_found": any(x in log for x in private + QUESTIONS[:9])}
    finally:
        bal.close()
        inst.close()
    return out


# --------------------------------------------------------------------------- capacity
def copy_knowledge(source: str, url: str) -> dict:
    src, dst = create_engine(f"sqlite:///{source}"), create_engine(url.replace("postgresql:", "postgresql+psycopg:", 1))
    from preventvital.models import Base
    n = {}
    names = [t.name for t in Base.metadata.sorted_tables if t.name.startswith("knowledge_") and "log" not in t.name]
    have = MetaData()
    have.reflect(src)
    with src.connect() as a, dst.begin() as b:
        for name in names:
            t = Base.metadata.tables[name]
            if name not in have.tables:
                continue
            cols = [c for c in t.c if c.name in have.tables[name].c]
            rows = [dict(r) for r in a.execute(select(*cols)).mappings()]
            for r in rows:
                if "ingested_by" in r:
                    r["ingested_by"] = None
            n[name] = len(rows)
            for i in range(0, len(rows), 1000):
                b.execute(insert(t), rows[i:i + 1000])
        for name in n:
            if "id" in Base.metadata.tables[name].c and str(Base.metadata.tables[name].c.id.type) == "INTEGER":
                b.execute(text(f"SELECT setval(pg_get_serial_sequence('{name}','id'), coalesce(max(id),1)) FROM {name}"))   # nosec B608
    return n


def pg(engine, sql):
    with engine.connect() as c:
        return c.execute(text(sql)).one()


def cpu_of(pattern: str) -> float:
    """CPU seconds used so far by the processes whose command line contains the pattern."""
    total, tick = 0.0, os.sysconf("SC_CLK_TCK")
    for d in Path("/proc").iterdir():
        if d.name.isdigit():
            try:
                if pattern in (d / "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace"):
                    f = (d / "stat").read_text().rsplit(")", 1)[1].split()
                    total += (int(f[11]) + int(f[12]) + int(f[13]) + int(f[14])) / tick
            except OSError:
                pass
    return total


STAT = ("SELECT xact_commit + xact_rollback, blks_hit, blks_read, tup_returned, "
        "(SELECT count(*) FROM pg_stat_activity WHERE datname = current_database()), pg_database_size(current_database()) "
        "FROM pg_stat_database WHERE datname = current_database()")


def level(inst, engine, crowd, ports, rate, seconds, reports) -> dict:
    m0, db0 = [inst.metrics(p) for p in ports], pg(engine, STAT)
    c0, w0 = cpu_of("postgres"), cpu_of("lab-worker")
    since = pg(engine, "SELECT now()")[0]
    connections = 0
    with Load(crowd, rate) as load:
        end = time.monotonic() + seconds
        gap = seconds / reports if reports else 0
        due = time.monotonic() + gap / 2
        k = 0
        while time.monotonic() < end:
            if reports and time.monotonic() >= due and k < reports:
                crowd[k % len(crowd)].upload(["report_text_basic.pdf", "report_table_lft.pdf", "report_image_png.png"][k % 3])
                k, due = k + 1, due + gap
            connections = max(connections, pg(engine, STAT)[4])
            time.sleep(1)
    t0 = time.monotonic()
    while time.monotonic() - t0 < 90 and pg(engine, "SELECT count(*) FROM lab_extraction_jobs WHERE status IN ('queued','running')")[0]:
        time.sleep(0.3)
    m1, db1 = [inst.metrics(p) for p in ports], pg(engine, STAT)
    with engine.connect() as c:
        jobs = c.execute(text("SELECT status, extract(epoch FROM finished_at - created_at) FROM lab_extraction_jobs "
                              "WHERE created_at >= :t"), {"t": since}).all()
    out = {"asked_per_second": rate, "people": len(crowd), "instances": len(ports), **load.result()}
    out["web_cpu_cores"] = [round((b["process_cpu_seconds_total"] - a["process_cpu_seconds_total"]) / load.seconds, 2)
                            for a, b in zip(m0, m1, strict=True)]
    out["web_memory_mb"] = [round(b["process_resident_memory_bytes"] / 1e6) for b in m1]
    out["database"] = {"cpu_cores": round((cpu_of("postgres") - c0) / load.seconds, 2), "connections_max": connections,
                       "transactions_per_request": round((db1[0] - db0[0]) / max(1, len(load.rows)), 1),
                       "cache_hit_share": round((db1[1] - db0[1]) / max(1, db1[1] - db0[1] + db1[2] - db0[2]), 4),
                       "size_mb": round(db1[5] / 1e6)}
    out["reports"] = {"uploaded": len(jobs), "states": dict(Counter(j[0] for j in jobs)),
                      "upload_to_result": summary([float(j[1]) for j in jobs if j[0] == "succeeded"]),
                      "worker_cpu_seconds": round(cpu_of("lab-worker") - w0, 1)}
    return out


def capacity(url: str, tmp: Path, knowledge: str | None, seconds: int) -> dict:
    inst, ports = Installation(url, tmp, "development", 3600), [5081, 5082]
    engine = create_engine(url.replace("postgresql:", "postgresql+psycopg:", 1), isolation_level="AUTOCOMMIT")
    out: dict = {"knowledge_rows": copy_knowledge(knowledge, url) if knowledge else {}}
    bal = Balancer(ports[:1], development=True)
    try:
        inst.web(ports[0])
        inst.worker()
        crowd = people(inst, bal.url, 24)
        t0 = time.perf_counter()
        first = crowd[0].call("POST", "/api/chat", "chat", json={"message": QUESTIONS[0]})
        out["first_search_s"] = round(time.perf_counter() - t0, 1)
        out["first_answer"] = (first.json()["response"].get("intent"), first.status_code)
        out["levels"] = [level(inst, engine, crowd[:n], ports[:1], rate, seconds, reports)
                         for n, rate, reports in ((12, 4, 3), (24, 8, 6), (24, 20, 6))]
        inst.web(ports[1])
        bal.ports = ports
        time.sleep(3)
        crowd[1].call("POST", "/api/chat", "chat", json={"message": QUESTIONS[0]})
        crowd[2].call("POST", "/api/chat", "chat", json={"message": QUESTIONS[0]})
        out["levels"].append(level(inst, engine, crowd, ports, 20, seconds, 6))
    finally:
        engine.dispose()
        bal.close()
        inst.close()
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("part", choices=("failures", "capacity", "both"))
    ap.add_argument("--out")
    ap.add_argument("--knowledge")
    ap.add_argument("--seconds", type=int, default=45, help="length of each load level")
    ap.add_argument("--steps", default="stop,loss,worker,database", help="which failures to try")
    a = ap.parse_args()
    server = os.environ["PREVENTVITAL_TEST_POSTGRES_URL"]
    if urlsplit(server).hostname not in ("127.0.0.1", "localhost"):
        print("refused: local PostgreSQL only")
        return 2
    random.seed(6)
    admin = create_engine(server.replace("postgresql:", "postgresql+psycopg:", 1), isolation_level="AUTOCOMMIT")
    out: dict = {"measured_on": time.strftime("%Y-%m-%d"), "synthetic_only": True, "independent": False, "real_host": False,
                 "machine": {"cpus": os.cpu_count(), "python": platform.python_version()}}
    for part in ("failures", "capacity"):
        if a.part not in (part, "both"):
            continue
        name, p = f"pvops_{secrets.token_hex(4)}", urlsplit(server)
        with admin.connect() as c:
            c.execute(text(f'CREATE DATABASE "{name}"'))
        url, tmp = urlunsplit((p.scheme, p.netloc, "/" + name, p.query, "")), Path(tempfile.mkdtemp(prefix="pv-ops-"))
        print(part, "logs:", tmp, file=sys.stderr)
        try:
            out[part] = failures(url, tmp, a.steps) if part == "failures" else capacity(url, tmp, a.knowledge, a.seconds)
        finally:
            admin.dispose()
            with admin.connect() as c:
                c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    print(json.dumps(out, indent=1))
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
