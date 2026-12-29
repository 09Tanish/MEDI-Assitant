"""
Numbers about the running service for a monitoring system (audit finding AUD-07-004).

GET /api/metrics answers in the Prometheus text format. It exists only when PREVENTVITAL_METRICS_TOKEN is set, and only for
callers that send it (`Authorization: Bearer …`). Labels are fixed words and route patterns such as `/labs/reports/<rid>`:
never an address, a person, a record number, a question or an error text. The numbers belong to this process, except for
`preventvital_report_queue` and `preventvital_alert`, which describe the installation.
"""
from __future__ import annotations

import hmac
import os
import threading
import time
from collections import defaultdict

from flask import Flask, abort, g, request
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from ..core.db import utcnow
from ..config import MEDIBOT
from ..version import commit, of
from . import security_monitor

BUCKETS = (0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0)
ALERTS_FOR = 30.0               # seconds for which the alerts of the installation are kept before they are counted again


class Metrics:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._seen: dict[tuple[str, str, str], list[float]] = defaultdict(lambda: [0] * (len(BUCKETS) + 1) + [0.0])
        self.started = time.time()
        self.active = 0

    def enter(self) -> None:
        with self._lock:
            self.active += 1

    def leave(self) -> None:
        with self._lock:
            self.active -= 1

    def observe(self, route: str, method: str, status: int, seconds: float) -> None:
        slot = next((i for i, b in enumerate(BUCKETS) if seconds <= b), len(BUCKETS))
        with self._lock:
            row = self._seen[route, method, f"{status // 100}xx"]
            row[slot] += 1
            row[-1] += seconds

    def lines(self) -> list[str]:
        out = ["# HELP preventvital_request_seconds Time to answer a request.",
               "# TYPE preventvital_request_seconds histogram"]
        with self._lock:
            rows = {k: list(v) for k, v in self._seen.items()}
        for (route, method, status), row in sorted(rows.items()):
            labels, total = f'route="{route}",method="{method}",status="{status}"', 0
            for bound, n in zip((*BUCKETS, "+Inf"), row, strict=False):
                total += int(n)
                out.append(f'preventvital_request_seconds_bucket{{{labels},le="{bound}"}} {total}')
            out += [f"preventvital_request_seconds_sum{{{labels}}} {row[-1]:.4f}",
                    f"preventvital_request_seconds_count{{{labels}}} {total}"]
        return out


def _gauge(name: str, value: float | int, labels: str = "", kind: str = "gauge") -> list[str]:
    return [f"# TYPE preventvital_{name} {kind}", f"preventvital_{name}{'{' + labels + '}' if labels else ''} {value}"]


def _memory() -> int:
    try:
        with open("/proc/self/statm") as fh:
            return int(fh.read().split()[1]) * os.sysconf("SC_PAGE_SIZE")     # Linux only; elsewhere the file is missing
    except (OSError, ValueError, IndexError):
        return 0


class Installation:
    """Alerts and the report queue, counted at most every ALERTS_FOR seconds."""

    def __init__(self, app: Flask) -> None:
        self._app, self._lock, self._until = app, threading.Lock(), 0.0
        self._lines: list[str] = []

    def lines(self) -> list[str]:
        with self._lock:
            if time.monotonic() >= self._until:
                self._lines, self._until = self._count(), time.monotonic() + ALERTS_FOR
            return self._lines

    def _count(self) -> list[str]:
        from ..labs.models import LabExtractionJob
        ext = self._app.extensions["preventvital"]
        with ext.db.session_factory() as s:
            alerts = security_monitor.status(s, ext, verify_audit=False)["alerts"]
            states = dict(s.execute(select(LabExtractionJob.status, func.count())
                                    .where(LabExtractionJob.status.in_(("queued", "running")))
                                    .group_by(LabExtractionJob.status)).tuples().all())
            oldest = s.scalar(select(func.min(LabExtractionJob.created_at)).where(LabExtractionJob.status == "queued"))
        out = ["# TYPE preventvital_report_queue gauge"]
        out += [f'preventvital_report_queue{{state="{k}"}} {states.get(k, 0)}' for k in ("queued", "running")]
        out += _gauge("report_queue_oldest_seconds", int((utcnow() - oldest).total_seconds()) if oldest else 0)
        out.append("# TYPE preventvital_alert gauge")
        out += [f'preventvital_alert{{code="{a["code"]}",severity="{a["severity"]}"}} 1' for a in alerts]
        return out


def _process(app: Flask, metrics: Metrics) -> list[str]:
    ext, t0 = app.extensions["preventvital"], time.perf_counter()
    try:
        with ext.db.engine.connect() as conn:
            conn.execute(select(1))
        database = 1
    except SQLAlchemyError:
        database = 0
    cpu = os.times()
    pool = getattr(ext.db.engine.pool, "checkedout", None)
    out = _gauge("info", 1, f'version="{of(app.extensions["preventvital"].cfg["APPLICATION"])[0]}",commit="{commit() or "unknown"}"')
    out += _gauge("start_time_seconds", int(metrics.started))
    out += _gauge("requests_active", metrics.active)
    out += _gauge("process_cpu_seconds_total", round(cpu.user + cpu.system, 2), kind="counter")
    out += _gauge("process_resident_memory_bytes", _memory())
    out += _gauge("process_threads", threading.active_count())
    out += _gauge("database_up", database)
    out += _gauge("database_seconds", round(time.perf_counter() - t0, 4))
    out += _gauge("database_connections_in_use", pool() if pool else 0)
    if store := app.extensions.get("medibot_store"):
        out += _gauge("chat_storage_degraded", int(store.degraded))
    return out


def init_metrics(app: Flask) -> None:
    token = app.extensions["preventvital"].cfg.get("METRICS_TOKEN")
    if not token:
        return
    metrics, installation = Metrics(), Installation(app)
    app.extensions["preventvital_metrics"] = metrics

    @app.before_request
    def _start():
        g.pv_measured = time.perf_counter()
        metrics.enter()

    @app.after_request
    def _observe(resp):
        t0 = g.get("pv_measured")
        if t0 is not None:
            route = "unmatched" if request.url_rule is None else str(request.url_rule)
            metrics.observe(route, request.method, resp.status_code, time.perf_counter() - t0)
        return resp

    @app.teardown_request
    def _end(_exc):
        if g.pop("pv_measured", None) is not None:
            metrics.leave()

    @app.get("/api/metrics")
    def _metrics():
        if not hmac.compare_digest(request.headers.get("Authorization", "").encode(), f"Bearer {token}".encode()):
            abort(404)                          # a stranger does not learn that it exists
        out = _process(app, metrics) + metrics.lines()
        try:
            if app.extensions["preventvital"].cfg["APPLICATION"] != MEDIBOT:
                out += installation.lines()     # accounts and reports: not the business of MediBot on its own
        except SQLAlchemyError:
            pass                                # preventvital_database_up already says so
        return "\n".join(out) + "\n", 200, {"Content-Type": "text/plain; version=0.0.4; charset=utf-8",
                                            "Cache-Control": "no-store"}
