"""
Measure response times of a RUNNING PreventVital server with synthetic data (Phase 13, §14).

    BASE=http://127.0.0.1:8000 SERVER_PID=<gunicorn worker pid> python tools/perf_probe.py > perf.json

It registers a fresh synthetic user, grants the needed consents, uploads synthetic reports, then times each
endpoint sequentially (N samples) and one endpoint under concurrent load. If SERVER_PID is given, the server
process's resident memory and CPU time are read from /proc before and after. Nothing here is a target or a
benchmark claim: it records what this machine measured, with the conditions written into the output.
"""
from __future__ import annotations

import json
import math
import os
import platform
import statistics
import sys
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_samples  # noqa: E402
import local_mailbox  # noqa: E402

BASE = os.environ.get("BASE", "http://127.0.0.1:8000").rstrip("/")
PASSWORD = "Synthetic-Perf-Pass-2026!"


class Client:
    """Minimal browser stand-in. Cookies are kept by hand so a production server reached over plain HTTP behind a
    TLS-terminating proxy (X-Forwarded-Proto: https, PREVENTVITAL_TRUSTED_PROXY_COUNT=1) can be measured too."""

    def __init__(self) -> None:
        self.cookies: dict[str, str] = {}
        self.opener = urllib.request.build_opener()
        self.csrf = None
        self.forwarded = os.environ.get("FORWARDED_PROTO")

    def register(self, email: str) -> None:
        """Needs a server that sends its mail to tools/local_mailbox.py; MAILBOX_DIR is the folder of that mailbox."""
        assert self.call("POST", "/api/v1/auth/register", {"email": email})[0] == 202
        token = local_mailbox.mailed_token(os.environ["MAILBOX_DIR"], email)
        assert self.call("POST", "/api/v1/auth/register/confirm", {"token": token, "password": PASSWORD})[0] == 201
        self.csrf = None

    def call(self, method: str, path: str, body=None, *, raw: bytes | None = None, ctype: str | None = None):
        headers = {"Accept": "application/json"}
        if self.forwarded:
            headers["X-Forwarded-Proto"] = self.forwarded
        if method != "GET":
            if self.csrf is None:
                self.csrf = self.call("GET", "/api/v1/auth/csrf")[1]["csrf_token"]
            headers["X-CSRF-Token"] = self.csrf
        if self.cookies:
            headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
        data = raw
        if body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
        elif ctype:
            headers["Content-Type"] = ctype
        req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
        t0 = time.perf_counter()
        try:
            with self.opener.open(req, timeout=180) as r:
                payload, status, set_cookies = r.read(), r.status, r.headers.get_all("Set-Cookie") or []
        except urllib.error.HTTPError as e:
            payload, status, set_cookies = e.read(), e.code, e.headers.get_all("Set-Cookie") or []
        for c in set_cookies:
            name, _, rest = c.partition("=")
            self.cookies[name.strip()] = rest.split(";", 1)[0]
        ms = (time.perf_counter() - t0) * 1000
        try:
            out = json.loads(payload)
        except ValueError:
            out = {"_bytes": len(payload)}
        if isinstance(out, dict) and "csrf_token" in out:
            self.csrf = out["csrf_token"]
        return status, out, ms

    def upload(self, data: bytes, name: str):
        boundary = uuid.uuid4().hex
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{name}\"\r\n"
                f"Content-Type: application/octet-stream\r\n\r\n").encode() + data + f"\r\n--{boundary}--\r\n".encode()
        return self.call("POST", "/api/v1/labs/reports", raw=body, ctype=f"multipart/form-data; boundary={boundary}")


def proc_stats(pid: str | None) -> dict | None:
    if not pid:
        return None
    try:
        status = Path(f"/proc/{pid}/status").read_text()
        rss = next(int(line.split()[1]) for line in status.splitlines() if line.startswith("VmRSS"))
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        ticks = os.sysconf("SC_CLK_TCK")
        return {"rss_mib": round(rss / 1024, 1), "cpu_seconds": round((int(fields[11]) + int(fields[12])) / ticks, 2)}
    except (OSError, StopIteration, ValueError):
        return None


def summarise(samples: list[float], statuses: list[int]) -> dict:
    s = sorted(samples)
    p95 = s[max(0, math.ceil(len(s) * 0.95) - 1)]   # nearest-rank
    return {"n": len(s), "p50_ms": round(statistics.median(s), 1), "p95_ms": round(p95, 1),
            "max_ms": round(s[-1], 1), "non_2xx": sum(1 for x in statuses if not 200 <= x < 300)}


def timed(fn, n: int) -> dict:
    times, codes = [], []
    for _ in range(n):
        status, _, ms = fn()
        times.append(ms)
        codes.append(status)
    return summarise(times, codes)


def main() -> int:
    pid = os.environ.get("SERVER_PID")
    before = proc_stats(pid)
    c = Client()
    email = f"perf.{uuid.uuid4().hex[:10]}@example.test"
    c.register(email)
    purposes = {p["purpose"]: p["notice_version"] for p in c.call("GET", "/api/v1/consents/purposes")[1]["purposes"]}
    for p in ("health_data_storage", "lab_report_processing", "health_tracking", "personalized_ai"):
        c.call("POST", "/api/v1/me/consents", {"purpose": p, "notice_version": purposes[p], "granted": True})
    results: dict = {}

    # laboratory processing: upload includes extraction (synchronous in this release)
    text_pdf, _ = lab_samples.sample("report_text_basic")
    scanned_pdf, _ = lab_samples.sample("report_scanned_vitamins")
    up = [c.upload(text_pdf, "synthetic.pdf") for _ in range(3)]
    results["lab_upload_and_extract_text_pdf"] = summarise([u[2] for u in up], [u[0] for u in up])
    ocr = [c.upload(scanned_pdf, "synthetic-scan.pdf") for _ in range(2)]
    results["lab_upload_and_extract_scanned_pdf_ocr"] = summarise([u[2] for u in ocr], [u[0] for u in ocr])
    rid = up[0][1]["report"]["id"]
    obs = c.call("GET", f"/api/v1/labs/reports/{rid}/observations")[1]["observations"]
    c.call("PATCH", f"/api/v1/labs/reports/{rid}/metadata", {"sample_date": "2026-03-12"})
    for o in obs:
        if o["unsure_fields"]:
            c.call("PATCH", f"/api/v1/labs/reports/{rid}/observations/{o['id']}", {"verified_fields": o["unsure_fields"]})
    st, _, ms = c.call("POST", f"/api/v1/labs/reports/{rid}/confirm", {"exclude": []})
    results["lab_confirm"] = {"status": st, "ms": round(ms, 1), "observations": len(obs)}

    n = int(os.environ.get("SAMPLES", "30"))
    endpoints = {
        "health_liveness": "/api/health", "readiness": "/api/ready", "auth_me": "/api/v1/auth/me",
        "lab_reports_list": "/api/v1/labs/reports", "report_summary": f"/api/v1/labs/reports/{rid}/summary",
        "lab_trends": "/api/v1/labs/trends", "lab_trend_ldl": "/api/v1/labs/trends/ldl_cholesterol",
        "vital_score": "/api/v1/vital-score", "risks": "/api/v1/risks", "vita_status": "/api/v1/vita/status",
        "spa_page_html": "/labs",
    }
    for name, path in endpoints.items():
        results[name] = timed(lambda p=path: c.call("GET", p), n)
    results["knowledge_ask"] = timed(lambda: c.call("POST", "/api/v1/knowledge/ask",
                                                    {"question": "What are the warning signs of a heart attack?"}),
                                     min(n, 20))
    personal = {"message": "Explain my latest lab report"}
    results["vita_personal_explanation"] = timed(lambda: c.call("POST", "/api/v1/vita/messages", personal), min(n, 20))
    results["vita_general_education"] = timed(lambda: c.call("POST", "/api/v1/vita/messages",
                                                             {"message": "What is high blood pressure?"}), min(n, 20))

    # concurrent requests on one read endpoint, separate sessions per thread would need separate users; the same
    # session is used, which is what one browser with several tabs does
    threads, per_thread = int(os.environ.get("THREADS", "8")), int(os.environ.get("PER_THREAD", "20"))
    path = f"/api/v1/labs/reports/{rid}/summary"

    def burst(_):
        return [c.call("GET", path) for _ in range(per_thread)]
    t0 = time.perf_counter()
    with ThreadPoolExecutor(threads) as pool:
        out = [r for chunk in pool.map(burst, range(threads)) for r in chunk]
    wall = time.perf_counter() - t0
    results["concurrent_report_summary"] = {**summarise([r[2] for r in out], [r[0] for r in out]),
                                            "threads": threads, "throughput_rps": round(len(out) / wall, 1)}
    after = proc_stats(pid)
    print(json.dumps({"base": BASE, "measured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                      "machine": {"python": platform.python_version(), "cpus": os.cpu_count(),
                                  "platform": platform.platform()},
                      "server_process": {"before": before, "after": after}, "results": results}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
