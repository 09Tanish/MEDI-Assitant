"""
Phase 25 (INT-10): timings of a RUNNING, isolated release container with synthetic people. Standard library only.

    FORWARDED_PROTO=https BASE=http://127.0.0.1:8009 PYTHONPATH=tools python tools/perf_release.py

First each request one after another, then a mixed workload: 8 signed-in people browse while each uploads one report.
It records what one machine measured. It is not a target or a capacity claim.
"""
from __future__ import annotations

import json
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

import perf_probe as pp

SAMPLE = (pp.Path(__file__).resolve().parents[1] / "samples/lab_reports/report_text_basic.pdf").read_bytes()
READS = {"overview page": "/overview", "ready": "/api/ready", "report list": "/api/v1/labs/reports",
         "one report": "/api/v1/labs/reports/{rid}", "results of a report": "/api/v1/labs/reports/{rid}/observations",
         "VITA status": "/api/v1/vita/status", "vital score": "/api/v1/vital-score", "risks": "/api/v1/risks"}


def person() -> pp.Client:
    c, email = pp.Client(), f"perf.{uuid.uuid4().hex[:12]}@example.test"
    for path in ("register", "login"):
        status, _, _ = c.call("POST", f"/api/v1/auth/{path}", {"email": email, "password": pp.PASSWORD})
        assert status in (200, 201), (path, status)
        c.csrf = None
    notices = {p["purpose"]: p["notice_version"] for p in c.call("GET", "/api/v1/consents/purposes")[1]["purposes"]}
    for purpose in ("health_data_storage", "lab_report_processing"):
        assert c.call("POST", "/api/v1/me/consents", {"purpose": purpose, "notice_version": notices[purpose],
                                                      "granted": True})[0] in (200, 201)
    return c


def upload_and_wait(c: pp.Client) -> tuple[str, float, float]:
    t0 = time.perf_counter()
    status, body, ms = c.upload(SAMPLE, "synthetic.pdf")
    assert status == 202, (status, body)
    rid = body["report"]["id"]
    while c.call("GET", f"/api/v1/labs/reports/{rid}")[1]["report"]["status"] in ("uploaded", "processing"):
        assert time.perf_counter() - t0 < 180
        time.sleep(0.25)
    return rid, ms, (time.perf_counter() - t0) * 1000


def main() -> None:
    assert urlsplit(pp.BASE).hostname in ("localhost", "127.0.0.1"), "local test deployments only"
    c = person()
    rid = upload_and_wait(c)[0]
    out = {"machine": {"cpus": pp.os.cpu_count(), "note": "client, server, worker and PostgreSQL on one machine"}}
    out["one_at_a_time"] = {k: pp.timed(lambda p=v: c.call("GET", p.format(rid=rid)), 40) for k, v in READS.items()}
    out["one_at_a_time"]["VITA question"] = pp.timed(
        lambda: c.call("POST", "/api/v1/vita/messages", {"message": "What does LDL cholesterol measure?"}), 10)
    out["one_at_a_time"]["VITA emergency"] = pp.timed(
        lambda: c.call("POST", "/api/v1/vita/messages", {"message": "I have crushing chest pain"}), 5)
    people = [person() for _ in range(8)]

    def session(p: pp.Client):
        with ThreadPoolExecutor(1) as one:
            up = one.submit(upload_and_wait, p)
            q = pp.Client()                       # its own connection, same sign-in
            q.cookies = dict(p.cookies)
            times, codes = [], []
            while not up.done() or len(times) < 40:
                for path in ("/overview", "/api/v1/labs/reports", "/api/v1/vita/status", "/api/v1/risks"):
                    status, _, ms = q.call("GET", path)
                    times.append(ms)
                    codes.append(status)
            return up.result(), times, codes

    t0 = time.perf_counter()
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(session, people))
    wall = time.perf_counter() - t0
    times, codes = [t for r in res for t in r[1]], [x for r in res for x in r[2]]
    out["mixed_8_people"] = {
        "page_and_api_reads": pp.summarise(times, codes), "requests_per_second": round(len(times) / wall, 1),
        "upload_answered": pp.summarise([r[0][1] for r in res], [202] * 8),
        "upload_to_result": pp.summarise([r[0][2] for r in res], [200] * 8)}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
