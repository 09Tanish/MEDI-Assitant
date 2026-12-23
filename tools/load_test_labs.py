#!/usr/bin/env python3
"""
Phase 24 (SEC-06, SEC-07, W22): load, limits, cancellation and crash recovery of queued report reading.

Starts its own gunicorn (production settings: 1 worker, 4 threads) and supervised lab workers on this machine against
the PostgreSQL server given by PREVENTVITAL_TEST_POSTGRES_URL, using a new database that is dropped afterwards.
All reports are the synthetic samples in samples/lab_reports. Refuses a database server that is not local.

    PREVENTVITAL_TEST_POSTGRES_URL=... PYTHONPATH=. python tools/load_test_labs.py --out docs/evaluation/phase24_load_test.json
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import secrets
import signal
import subprocess   # nosec B404 - fixed commands
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import requests
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from local_mailbox import Mailbox, mailed_token  # noqa: E402

MAIL_DIR = str(Path(tempfile.gettempdir()) / f"pv-load-mail-{os.getpid()}")
SAMPLES = ROOT / "samples/lab_reports"
PASSWORD = "Synthetic-Passw0rd-For-Tests"   # nosec B105
PORT = 5077
BASE = f"http://127.0.0.1:{PORT}"
MIX = ["report_text_basic.pdf", "report_table_lft.pdf", "report_scanned_vitamins.pdf", "report_image_png.png"]


def pct(xs, q):
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(q * (len(xs) - 1) + 0.5))], 3) if xs else None


def summary(xs):
    return {"n": len(xs), "median_s": pct(xs, .5), "p95_s": pct(xs, .95), "max_s": pct(xs, 1)}


class Client:
    def __init__(self):
        self.s = requests.Session()
        self.s.trust_env = False
        email = f"load-{secrets.token_hex(6)}@example.test"
        self.post("/api/v1/auth/register", {"email": email})
        self.post("/api/v1/auth/register/confirm", {"token": mailed_token(MAIL_DIR, email), "password": PASSWORD})
        purposes = {p["purpose"]: p["notice_version"] for p in self.get("/api/v1/consents/purposes").json()["purposes"]}
        for p in ("health_data_storage", "lab_report_processing"):
            self.post("/api/v1/me/consents", {"purpose": p, "notice_version": purposes[p], "granted": True})

    def token(self):
        return {"X-CSRF-Token": self.get("/api/v1/auth/csrf").json()["csrf_token"]}

    def get(self, path):
        return self.s.get(BASE + path, timeout=60)

    def post(self, path, body):
        r = self.s.post(BASE + path, json=body, headers=self.token(), timeout=60)
        assert r.status_code < 300, (path, r.status_code, r.text[:200])
        return r

    def upload(self, name, data=None):
        data = data if data is not None else (SAMPLES / name).read_bytes()
        h = self.token()
        t0 = time.perf_counter()
        r = self.s.post(BASE + "/api/v1/labs/reports", files={"file": (name, data)}, headers=h, timeout=60)
        return r, time.perf_counter() - t0


class Env:
    def __init__(self, url: str, workers: int, tmp: Path, **extra):
        from cryptography.fernet import Fernet
        self.box = Mailbox(directory=MAIL_DIR).__enter__()      # registration needs the mailed link
        self.env = {**os.environ, "PREVENTVITAL_MAIL_TRANSPORT": "smtp", "PREVENTVITAL_SMTP_HOST": "127.0.0.1",
                    "PREVENTVITAL_SMTP_PORT": str(self.box.port), "PREVENTVITAL_SMTP_SECURITY": "local",
                    "PREVENTVITAL_SMTP_FROM": "no-reply@example.test", "PREVENTVITAL_ENV": "development", "DATABASE_URL": url, "PYTHONPATH": str(ROOT),
                    "PREVENTVITAL_LAB_PROCESS_INLINE": "0", "PREVENTVITAL_LAB_STORAGE_DIR": str(tmp / "labs"),
                    "PREVENTVITAL_KNOWLEDGE_DIR": str(tmp / "k"), "MEDIBOT_DB_PATH": str(tmp / "chat.db"),
                    "MEDIBOT_SECRET_KEY": secrets.token_urlsafe(48), "PREVENTVITAL_DATA_KEYS": Fernet.generate_key().decode(),
                    "PREVENTVITAL_DB_STATEMENT_TIMEOUT_MS": "30000", "PREVENTVITAL_LAB_WORKER_MEMORY_MB": "4096",
                    "PREVENTVITAL_EMBEDDING_BACKEND": "hashing", "PV_LOAD_TEST": "1", "PORT": str(PORT), **extra}
        self.log = open(tmp / "servers.log", "ab")
        self.flask = [sys.executable, "-m", "flask", "--app", "app", "preventvital"]
        subprocess.run(self.flask + ["migrate"], env=self.env, cwd=ROOT, check=True, stdout=self.log, stderr=self.log)   # nosec B603
        self.web = subprocess.Popen([sys.executable, "-m", "gunicorn", "tools.load_test_labs:wsgi()", "--workers", "1",   # nosec B603
                                     "--threads", "4", "--bind", f"127.0.0.1:{PORT}", "--timeout", "120"],
                                    env=self.env, cwd=ROOT, stdout=self.log, stderr=self.log)
        self.workers = []
        self.scale(workers)
        for _ in range(120):
            try:
                if requests.get(BASE + "/api/health", timeout=2).ok:
                    return
            except requests.RequestException:
                time.sleep(0.5)
        self.close()
        raise RuntimeError("the web server did not start")

    def scale(self, n):
        while len(self.workers) > n:
            w = self.workers.pop()
            w.terminate()
            w.wait(40)
        while len(self.workers) < n:
            self.workers.append(subprocess.Popen([sys.executable, "deploy/supervise.py", "--"] + self.flask + ["lab-worker", "--hard-deadline", "--poll-seconds", "0.5"],   # nosec B603
                                                 env=self.env, cwd=ROOT, stdout=self.log, stderr=self.log))

    def children(self):
        out = subprocess.run(["pgrep", "-f", "^[^ ]*python[^ ]* -m flask .*lab-worker --hard-deadline"], capture_output=True, text=True).stdout   # nosec
        return [int(x) for x in out.split()]

    def close(self):
        self.scale(0)
        self.web.terminate()
        self.web.wait(40)
        self.box.__exit__()
        self.log.close()


def wsgi():
    """The normal application with registration and upload limits raised: this test measures reading, not the limiter."""
    from app import create_app
    from preventvital.config import BaseConfig
    return create_app(overrides={"RATE_LIMITS": {k: (10**6, 60) for k in BaseConfig.RATE_LIMITS}})


def wait_jobs(engine, timeout=600):
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        with engine.connect() as c:
            if not c.execute(text("SELECT count(*) FROM lab_extraction_jobs WHERE status IN ('queued','running')")).scalar():
                return time.monotonic() - t0
        time.sleep(0.25)
    raise RuntimeError("jobs did not finish")


def job_times(engine, since):
    with engine.connect() as c:
        rows = c.execute(text("SELECT extract(epoch FROM finished_at-created_at), extract(epoch FROM finished_at-started_at),"
                              " status, error_code FROM lab_extraction_jobs WHERE created_at >= :t"), {"t": since}).all()
    states: dict = {}
    for r in rows:
        states[f"{r[2]}{':' + r[3] if r[3] else ''}"] = states.get(f"{r[2]}{':' + r[3] if r[3] else ''}", 0) + 1
    return ([float(r[0]) for r in rows if r[2] == "succeeded"], [float(r[1]) for r in rows if r[2] == "succeeded"], states)


def throughput(env, engine, workers, users, per_user):
    env.scale(workers)
    while len(env.children()) < workers:
        time.sleep(0.2)
    time.sleep(3)
    clients = [Client() for _ in range(users)]
    since, t0 = datetime.now(timezone.utc), time.monotonic()
    page, stop = [], []

    def browse():
        s = requests.Session()
        while not stop:
            a = time.perf_counter()
            s.get(BASE + "/api/health", timeout=30)
            page.append(time.perf_counter() - a)
            time.sleep(0.1)

    with ThreadPoolExecutor(users + 1) as ex:
        b = ex.submit(browse)
        def run(ci):
            return [clients[ci].upload(MIX[(ci + j) % len(MIX)]) for j in range(per_user)]
        ups = [x for f in [ex.submit(run, i) for i in range(users)] for x in f.result()]
        wait_jobs(engine)
        wall = time.monotonic() - t0
        stop.append(1)
        b.result()
    total, service, states = job_times(engine, since)
    return {"workers": workers, "concurrent_users": users, "reports": len(ups),
            "upload_status": sorted({r.status_code for r, _ in ups}), "upload_request": summary([d for _, d in ups]),
            "upload_to_result": summary(total), "reading_time": summary(service), "job_states": states,
            "reports_per_minute": round(len(total) / wall * 60, 1), "web_response_during_load": summary(page)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    a = ap.parse_args()
    server = os.environ["PREVENTVITAL_TEST_POSTGRES_URL"]
    if urlsplit(server).hostname not in ("127.0.0.1", "localhost"):
        print("refused: local PostgreSQL only")
        return 2
    name = f"pvload_{secrets.token_hex(4)}"
    admin = create_engine(re.sub(r"^postgresql:", "postgresql+psycopg:", server), isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f'CREATE DATABASE "{name}"'))
    p = urlsplit(server)
    url = urlunsplit((p.scheme, p.netloc, "/" + name, p.query, ""))
    engine = create_engine(re.sub(r"^postgresql:", "postgresql+psycopg:", url))
    out: dict = {"measured_on": time.strftime("%Y-%m-%d"), "synthetic_only": True, "independent": False,
                 "machine": {"cpus": os.cpu_count(), "python": platform.python_version(), "platform": platform.platform()},
                 "setup": "gunicorn 1 worker x 4 threads, PostgreSQL 16 and all lab workers on the same machine; "
                          "mix of 2 text PDFs, 1 scanned PDF and 1 PNG per 4 reports"}
    tmp = Path(tempfile.mkdtemp(prefix="pv-load-"))
    env = None
    try:
        env = Env(url, 1, tmp)
        out["throughput"] = [throughput(env, engine, 1, 8, 2), throughput(env, engine, 2, 8, 3),
                             throughput(env, engine, 3, 12, 3)]
        # per-person limit, cancellation and retry with no worker running
        env.scale(0)
        c = Client()
        codes = [c.upload(MIX[0])[0] for _ in range(4)]
        rid = codes[0].json()["report"]["id"]
        cancel = c.s.post(f"{BASE}/api/v1/labs/reports/{rid}/cancel", json={}, headers=c.token(), timeout=30)
        retry = c.s.post(f"{BASE}/api/v1/labs/reports/{rid}/retry", json={}, headers=c.token(), timeout=30)
        out["per_person_limit"] = {"upload_status": [r.status_code for r in codes], "cancel": cancel.status_code,
                                   "retry": retry.status_code}
        # malformed files with a worker running
        png = (SAMPLES / MIX[3]).read_bytes()
        pdf = (SAMPLES / MIX[0]).read_bytes()
        bad = {"empty.pdf": b"", "text_named_pdf.pdf": b"hello", "cut.pdf": pdf[: len(pdf) // 3],
               "header_only.pdf": b"%PDF-1.7\n%%EOF", "cut.png": png[: len(png) // 2], "random.png": png[:64] + os.urandom(5000),
               "zip.pdf": b"PK\x03\x04" + os.urandom(500),
               "deep_nesting.pdf": b"%PDF-1.4\n1 0 obj\n" + b"[" * 200000 + b"\nendobj\n%%EOF"}
        env.scale(1)
        wait_jobs(engine)
        res = {}
        for k, v in bad.items():
            r, d = Client().upload(k, v)
            res[k] = {"status": r.status_code, "code": (r.json() or {}).get("code"), "seconds": round(d, 3)}
        wait_jobs(engine)
        out["malformed_files"] = res
        # crash recovery: kill -9 the reader in the middle of a scanned document
        since = datetime.now(timezone.utc)
        c = Client()
        c.upload(MIX[2])
        for _ in range(400):
            with engine.connect() as conn:
                if conn.execute(text("SELECT count(*) FROM lab_extraction_jobs WHERE status='running'")).scalar():
                    break
            time.sleep(0.02)
        victim = env.children()[0]
        os.kill(victim, signal.SIGKILL)
        t0 = time.monotonic()
        while not (set(env.children()) - {victim}):
            time.sleep(0.05)
        restarted = time.monotonic() - t0
        with engine.begin() as conn:   # do not wait the whole lease: expire it, as five minutes of waiting would
            expired = conn.execute(text("UPDATE lab_extraction_jobs SET lease_expires_at = now() - interval '1 second' "
                                        "WHERE status='running'")).rowcount
        wait_jobs(engine)
        out["killed_worker"] = {"new_worker_after_s": round(restarted, 2), "jobs_interrupted": expired,
                                "job_states": job_times(engine, since)[2],
                                "note": "The lease (300 s) was expired by hand. Without that, the report waits up to 300 s."}
        # overall limit
        env.close()
        env = Env(url, 0, tmp, PREVENTVITAL_LAB_QUEUE_MAX_TOTAL="5")
        cs = [Client() for _ in range(4)]
        out["overall_limit_5"] = {"upload_status": [x.upload(MIX[0])[0].status_code for x in cs for _ in range(2)]}
    finally:
        if env:
            env.close()
        engine.dispose()
        with admin.connect() as c:
            c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    print(json.dumps(out, indent=1))
    if a.out:
        (ROOT / a.out).write_text(json.dumps(out, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
