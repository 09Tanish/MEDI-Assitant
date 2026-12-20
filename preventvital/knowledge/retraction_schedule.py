"""
Phase 18C (I05 completion): scheduled retraction monitoring, failure alerts and quarantine verification.

`retraction_monitor.run` performs one check. This module makes repeated checks safe to schedule from an external
scheduler (cron, a systemd timer, a Render cron job or a Kubernetes CronJob). The scheduler calls
`tools/evidence_intelligence.py retraction-schedule` often (for example hourly); the command decides itself whether a
check is due, so a missed or duplicated trigger does no harm:

  due          the last completed run is older than `interval_days` (default 7), or there is none, or `force`
  single run   an exclusive lock file prevents overlapping runs; a lock older than LOCK_STALE_SECONDS is taken over
               (a crashed run must not block monitoring forever) and the takeover is itself alerted
  alerts       written to an append-only alert file AND logged at ERROR/WARNING with a stable event name, so the
               platform's log alerting can page someone. The command exits non-zero on any error-level alert, so the
               scheduler marks the job failed. Alert kinds:
                 run_failed                     the check raised (network down, parser error, ...)        error
                 service_unavailable            a bibliographic service answered none of its requests     error
                 service_partial_failure        some requests to a service failed                          warning
                 quarantine_applied             a retraction / withdrawal / concern quarantined a source   warning
                 quarantine_verification_failed a quarantined source is still eligible for retrieval, a
                                                quarantine finding has no active entry, or a retracted entry
                                                was released                                               error
                 monitoring_overdue             no completed run for more than 2 x interval_days           error
  verification after every run, every active quarantine entry is checked against the live eligibility filter that
               retrieval uses (`eligibility.load_state`), so a quarantine that does not actually exclude its source is
               reported instead of assumed.

What this module does NOT claim: that a scheduler exists in any deployment. The state file's `scheduler` block says
`configured: false, verified: false` until an operator records the deployed schedule and the date it was seen
running (`record_schedule`). Nothing here sends e-mail or pages anyone by itself; it produces the alert records and
log events that an operator's alerting must be pointed at (docs/research/RETRACTION_MONITORING.md).
"""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import eligibility as E
from . import retraction_monitor as R

DEFAULT_INTERVAL_DAYS = 7
LOCK_STALE_SECONDS = 6 * 3600
ALERTS_PATH = E.LIFECYCLE_DIR / "retraction_alerts.json"
LOCK_PATH = E.LIFECYCLE_DIR / ".retraction_monitor.lock"
EVENT = "knowledge.retraction_monitor.alert"
ERROR_KINDS = {"run_failed", "service_unavailable", "quarantine_verification_failed", "monitoring_overdue"}

log = logging.getLogger("preventvital.knowledge.retraction")


def _now(now: datetime | None) -> datetime:
    return now or datetime.now(timezone.utc)


def _read(path: Path) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}


def _last_run(state: dict) -> datetime | None:
    try:
        return datetime.fromisoformat(state["last_run"])
    except (KeyError, TypeError, ValueError):
        return None


def is_due(state: dict, *, interval_days: int = DEFAULT_INTERVAL_DAYS, now: datetime | None = None) -> bool:
    last = _last_run(state)
    return last is None or _now(now) - last >= timedelta(days=interval_days)


def is_overdue(state: dict, *, interval_days: int = DEFAULT_INTERVAL_DAYS, now: datetime | None = None) -> bool:
    last = _last_run(state)
    return last is None or _now(now) - last > timedelta(days=2 * interval_days)


def raise_alert(kind: str, detail: str, *, path: Path = ALERTS_PATH, now: datetime | None = None,
                context: dict | None = None) -> dict:
    """Append an alert (append-only) and log it. Never contains patient data: only source ids and service names."""
    severity = "error" if kind in ERROR_KINDS else "warning"
    data = _read(path) or {"_about": "Phase 18C retraction-monitor alerts (append-only). Acknowledge by adding an "
                                     "entry to `acknowledgements`; nothing is deleted.",
                           "alerts": [], "acknowledgements": []}
    alert = {"alert_id": f"RA-{len(data['alerts']) + 1:05d}", "kind": kind, "severity": severity,
             "raised_at": _now(now).isoformat(timespec="seconds"), "detail": detail[:500],
             "context": context or {}}
    data["alerts"].append(alert)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
    (log.error if severity == "error" else log.warning)("%s %s: %s", EVENT, kind, detail[:200],
                                                         extra={"event": EVENT, "alert_kind": kind})
    return alert


def open_alerts(path: Path = ALERTS_PATH) -> list[dict]:
    data = _read(path)
    acked = {a["alert_id"] for a in data.get("acknowledgements", [])}
    return [a for a in data.get("alerts", []) if a["alert_id"] not in acked]


def acknowledge(alert_id: str, *, actor: str, note: str, path: Path = ALERTS_PATH,
                now: datetime | None = None) -> dict:
    if not actor or not note:
        raise ValueError("acknowledging an alert needs the person and a note")
    data = _read(path)
    if alert_id not in {a["alert_id"] for a in data.get("alerts", [])}:
        raise ValueError(f"no alert {alert_id}")
    ack = {"alert_id": alert_id, "actor": actor, "note": note[:500], "at": _now(now).isoformat(timespec="seconds")}
    data.setdefault("acknowledgements", []).append(ack)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
    return ack


def verify_quarantine(state: dict, *, quarantine_path: Path = E.QUARANTINE_PATH,
                      eligibility_paths: list[Path] | None = None) -> dict:
    """Check that quarantines really exclude their sources from retrieval (the same filter retrieval uses)."""
    data = E._read(quarantine_path)
    active = E.active_quarantine(data)
    paths = eligibility_paths or [E.RETIRED_PATH, quarantine_path, E.GUIDELINE_REGISTRY_PATH, E.CLASSIFICATION_PATH]
    elig = E.load_state(paths)
    problems = []
    for q in active:
        if elig.eligible(q["source_id"]):
            problems.append({"source_id": q["source_id"], "problem": "quarantined_but_eligible",
                             "entry_id": q["entry_id"]})
    active_pairs = {(q["source_id"], q["reason"]) for q in active}
    for f in state.get("findings", []):
        if f.get("action", "").startswith("quarantine:"):
            reason = f["action"].split(":", 1)[1]
            if (f["source_id"], reason) not in active_pairs:
                problems.append({"source_id": f["source_id"], "problem": "finding_without_active_quarantine",
                                 "reason": reason})
    by_id = {q["entry_id"]: q for q in data.get("entries", [])}
    for rel in data.get("releases", []):
        if by_id.get(rel["entry_id"], {}).get("reason") in E.NEVER_RELEASABLE:
            problems.append({"source_id": by_id[rel["entry_id"]]["source_id"], "problem": "retraction_released",
                             "entry_id": rel["entry_id"]})
    return {"active_entries": len(active), "checked": len(active), "problems": problems, "ok": not problems}


def _acquire_lock(path: Path, now: datetime | None) -> tuple[bool, bool]:
    """Returns (acquired, took_over_stale_lock)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        try:
            age = time.time() - path.stat().st_mtime
        except FileNotFoundError:
            return _acquire_lock(path, now)
        if age < LOCK_STALE_SECONDS:
            return False, False
        path.unlink(missing_ok=True)
        acquired, _ = _acquire_lock(path, now)
        return acquired, acquired
    with os.fdopen(fd, "w") as fh:
        fh.write(_now(now).isoformat(timespec="seconds"))
    return True, False


def scheduled_run(records, *, interval_days: int = DEFAULT_INTERVAL_DAYS, force: bool = False,
                  now: datetime | None = None, state_path: Path = R.STATE_PATH, alerts_path: Path = ALERTS_PATH,
                  lock_path: Path = LOCK_PATH, quarantine_path: Path = E.QUARANTINE_PATH,
                  eligibility_paths: list[Path] | None = None, run_fn=None, **run_kw) -> dict:
    """One scheduler tick. Returns {"outcome": ..., "alerts": [...], "verification": ...}; never raises."""
    run_fn = run_fn or R.run
    prev = _read(state_path)
    alerts: list[dict] = []

    def alert(kind, detail, context=None):
        alerts.append(raise_alert(kind, detail, path=alerts_path, now=now, context=context))

    if not force and not is_due(prev, interval_days=interval_days, now=now):
        return {"outcome": "not_due", "last_run": prev.get("last_run"), "alerts": alerts}
    acquired, took_over = _acquire_lock(lock_path, now)
    if not acquired:
        return {"outcome": "locked", "alerts": alerts}
    try:
        if took_over:
            alert("run_failed", "A previous monitoring run left a stale lock (it crashed or was killed); "
                                "this run took the lock over.")
        try:
            state = run_fn(records, state_path=state_path, quarantine_path=quarantine_path, **run_kw)
        except Exception as exc:  # noqa: BLE001 - a failed check is an alert, never silence
            alert("run_failed", f"Retraction check failed: {type(exc).__name__}")
            if is_overdue(prev, interval_days=interval_days, now=now):
                alert("monitoring_overdue", f"No completed retraction check since {prev.get('last_run') or 'ever'}.")
            return {"outcome": "failed", "alerts": alerts}
        for service, a in (state.get("availability") or {}).items():
            if a.get("attempted") and not a.get("succeeded"):
                alert("service_unavailable", f"{service}: none of {a['attempted']} requests succeeded.",
                      {"service": service})
            elif a.get("failures"):
                alert("service_partial_failure", f"{service}: {len(a['failures'])} of {a['attempted']} requests "
                      "failed; those records were not checked by this service.",
                      {"service": service, "targets": [f["target"] for f in a["failures"]][:20]})
        if state.get("quarantined_entries"):
            alert("quarantine_applied", f"{len(state['quarantined_entries'])} source(s) quarantined; a reviewer must "
                  "confirm the notices.", {"entries": state["quarantined_entries"]})
        verification = verify_quarantine(state, quarantine_path=quarantine_path, eligibility_paths=eligibility_paths)
        if not verification["ok"]:
            alert("quarantine_verification_failed", f"{len(verification['problems'])} quarantine problem(s).",
                  {"problems": verification["problems"][:20]})
        state["scheduler"] = {**(prev.get("scheduler") or {"configured": False, "verified": False}),
                              **(state.get("scheduler") or {}),
                              "mechanism": "external scheduler calls `tools/evidence_intelligence.py "
                                           "retraction-schedule`; the command decides whether a run is due",
                              "interval_days": interval_days,
                              "last_scheduled_tick": _now(now).isoformat(timespec="seconds"),
                              "last_verification": verification}
        state_path.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n")
        return {"outcome": "ran", "alerts": alerts, "verification": verification,
                "findings": len(state.get("findings", []))}
    finally:
        lock_path.unlink(missing_ok=True)


def record_schedule(*, description: str, seen_running_on: str, actor: str, state_path: Path = R.STATE_PATH) -> dict:
    """An operator records a deployed schedule after seeing it run. This is the only way `verified` becomes true."""
    if not description or not seen_running_on or not actor:
        raise ValueError("recording a schedule needs its description, the date it was seen running, and the person")
    state = _read(state_path)
    state["scheduler"] = {**(state.get("scheduler") or {}), "configured": True, "verified": True,
                          "description": description[:300], "seen_running_on": seen_running_on,
                          "recorded_by": actor[:120]}
    state_path.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n")
    return state["scheduler"]


def status(*, interval_days: int = DEFAULT_INTERVAL_DAYS, now: datetime | None = None,
           state_path: Path = R.STATE_PATH, alerts_path: Path = ALERTS_PATH) -> dict:
    state = _read(state_path)
    return {"last_run": state.get("last_run"), "due": is_due(state, interval_days=interval_days, now=now),
            "overdue": is_overdue(state, interval_days=interval_days, now=now),
            "scheduler": state.get("scheduler") or {"configured": False, "verified": False},
            "open_alerts": len(open_alerts(alerts_path)), "interval_days": interval_days}
